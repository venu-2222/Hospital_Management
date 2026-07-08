import datetime

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from .models import Doctor, DoctorTimeSlot, Appointment, get_slots_for_doctor_on_date


def next_weekday(weekday_code):
    """Return the next date (from today) that falls on the given weekday code, e.g. 'mon'."""
    target = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].index(weekday_code)
    today = datetime.date.today()
    days_ahead = (target - today.weekday()) % 7
    days_ahead = days_ahead if days_ahead != 0 else 7  # always pick a day in the future
    return today + datetime.timedelta(days=days_ahead)


class DoctorScheduleTests(TestCase):
    def setUp(self):
        self.doctor = Doctor.objects.create(
            name="Jane Smith",
            department="cardiology",
            specialization="Interventional Cardiology",
            consultation_fee=500,
            available_days="mon,wed,fri",
        )
        DoctorTimeSlot.objects.create(
            doctor=self.doctor, weekday="mon",
            start_time=datetime.time(9, 0), end_time=datetime.time(12, 0),
        )

    def test_hourly_slots_generated_correctly(self):
        window = self.doctor.time_slots.first()
        self.assertEqual(window.hourly_slots(), ["09:00-10:00", "10:00-11:00", "11:00-12:00"])

    def test_available_slots_exclude_booked_ones(self):
        monday = next_weekday("mon")
        Appointment.objects.create(
            patient_name="Alice", patient_phone="9999999999", doctor=self.doctor,
            appointment_date=monday, time_slot="10:00-11:00", consultation_reason="Checkup",
        )
        available, booked = get_slots_for_doctor_on_date(self.doctor, monday)
        self.assertNotIn("10:00-11:00", available)
        self.assertIn("10:00-11:00", booked)
        self.assertIn("09:00-10:00", available)
        self.assertIn("11:00-12:00", available)

    def test_no_schedule_means_no_slots(self):
        tuesday = next_weekday("tue")  # doctor has no Tuesday window
        available, _ = get_slots_for_doctor_on_date(self.doctor, tuesday)
        self.assertEqual(available, [])


class AppointmentBookingTests(TestCase):
    def setUp(self):
        self.doctor = Doctor.objects.create(
            name="John Doe",
            department="general",
            specialization="General Physician",
            consultation_fee=300,
            available_days="mon,tue,wed,thu,fri",
        )
        self.monday = next_weekday("mon")
        DoctorTimeSlot.objects.create(
            doctor=self.doctor, weekday="mon",
            start_time=datetime.time(9, 0), end_time=datetime.time(11, 0),
        )

    def test_booking_a_valid_slot_succeeds(self):
        response = self.client.post(
            reverse("book_appointment"),
            {
                "patient_name": "Alice", "patient_phone": "9999999999",
                "doctor": self.doctor.id, "appointment_date": self.monday,
                "time_slot": "09:00-10:00", "consultation_reason": "Checkup",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Appointment.objects.filter(time_slot="09:00-10:00").count(), 1)

    def test_double_booking_prevented(self):
        Appointment.objects.create(
            patient_name="Alice", patient_phone="9999999999", doctor=self.doctor,
            appointment_date=self.monday, time_slot="09:00-10:00", consultation_reason="Checkup",
        )
        response = self.client.post(
            reverse("book_appointment"),
            {
                "patient_name": "Bob", "patient_phone": "8888888888",
                "doctor": self.doctor.id, "appointment_date": self.monday,
                "time_slot": "09:00-10:00", "consultation_reason": "Fever",
            },
        )
        self.assertEqual(response.status_code, 200)  # re-rendered with form errors
        self.assertEqual(Appointment.objects.filter(time_slot="09:00-10:00").count(), 1)

    def test_booking_outside_working_hours_rejected(self):
        response = self.client.post(
            reverse("book_appointment"),
            {
                "patient_name": "Carl", "patient_phone": "7777777777",
                "doctor": self.doctor.id, "appointment_date": self.monday,
                "time_slot": "14:00-15:00", "consultation_reason": "Checkup",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Appointment.objects.filter(time_slot="14:00-15:00").count(), 0)

    def test_doctor_list_view(self):
        response = self.client.get(reverse("doctor_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "John Doe")

    def test_available_slots_endpoint_excludes_booked(self):
        Appointment.objects.create(
            patient_name="Alice", patient_phone="9999999999", doctor=self.doctor,
            appointment_date=self.monday, time_slot="09:00-10:00", consultation_reason="Checkup",
        )
        response = self.client.get(
            reverse("get_available_slots"),
            {"doctor_id": self.doctor.id, "date": self.monday.isoformat()},
        )
        data = response.json()
        self.assertNotIn("09:00-10:00", data["available_slots"])
        self.assertIn("10:00-11:00", data["available_slots"])


class DoctorCRUDTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff_user = User.objects.create_user(username="staffuser", password="pass1234", is_staff=True)
        self.client.login(username="staffuser", password="pass1234")

    def test_add_doctor(self):
        response = self.client.post(
            reverse("doctor_add"),
            {
                "name": "New Doc", "department": "neurology", "specialization": "Neuro",
                "consultation_fee": "700", "available_days": "mon,tue", "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Doctor.objects.filter(name="New Doc").exists())

    def test_manage_doctors_requires_staff(self):
        self.client.logout()
        response = self.client.get(reverse("manage_doctors"))
        self.assertEqual(response.status_code, 302)  # redirected to login

    def test_add_working_hours(self):
        doctor = Doctor.objects.create(
            name="Sched Doc", department="general", specialization="GP",
            consultation_fee=100, available_days="mon",
        )
        response = self.client.post(
            reverse("doctor_schedule", args=[doctor.id]),
            {"weekday": "mon", "start_time": "09:00", "end_time": "12:00"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(DoctorTimeSlot.objects.filter(doctor=doctor).exists())

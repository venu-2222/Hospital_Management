from django.db import models


DEPARTMENT_CHOICES = [
    ("cardiology", "Cardiology"),
    ("pediatrics", "Pediatrics"),
    ("orthopedics", "Orthopedics"),
    ("neurology", "Neurology"),
    ("general", "General Medicine"),
    ("dermatology", "Dermatology"),
]

DAYS_CHOICES = [
    ("mon", "Monday"),
    ("tue", "Tuesday"),
    ("wed", "Wednesday"),
    ("thu", "Thursday"),
    ("fri", "Friday"),
    ("sat", "Saturday"),
    ("sun", "Sunday"),
]

STATUS_CHOICES = [
    ("pending", "Pending"),
    ("confirmed", "Confirmed"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]

class Doctor(models.Model):
    name = models.CharField(max_length=150)
    department = models.CharField(max_length=50, choices=DEPARTMENT_CHOICES)
    specialization = models.CharField(max_length=200)
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2)
    available_days = models.CharField(
        max_length=100,
        help_text="Comma separated day codes, e.g. mon,tue,wed",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"Dr. {self.name} ({self.get_department_display()})"

    def available_days_list(self):
        codes = [d.strip() for d in self.available_days.split(",") if d.strip()]
        lookup = dict(DAYS_CHOICES)
        return [lookup.get(c, c) for c in codes]


class DoctorTimeSlot(models.Model):
    """A working-hours window for a doctor on a given weekday.
    e.g. Dr. Rao works Mondays 09:00-13:00 -> generates hourly slots 09:00-10:00, 10:00-11:00, ...
    Admins manage these directly; booking only ever offers slots derived from here,
    minus whatever is already booked for that specific date.
    """

    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="time_slots")
    weekday = models.CharField(max_length=3, choices=DAYS_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.doctor.name} - {self.get_weekday_display()} {self.start_time.strftime('%H:%M')}-{self.end_time.strftime('%H:%M')}"

    def hourly_slots(self):
        """Break this window into 1-hour slot strings like '09:00-10:00'."""
        import datetime as _dt

        slots = []
        current = _dt.datetime.combine(_dt.date.today(), self.start_time)
        end = _dt.datetime.combine(_dt.date.today(), self.end_time)
        while current + _dt.timedelta(hours=1) <= end:
            next_hour = current + _dt.timedelta(hours=1)
            slots.append(f"{current.strftime('%H:%M')}-{next_hour.strftime('%H:%M')}")
            current = next_hour
        return slots


def get_slots_for_doctor_on_date(doctor, target_date):
    """Returns (available_slots, booked_slots) for a doctor on a specific date.
    Available slots come from the doctor's DoctorTimeSlot schedule for that weekday,
    minus any slot already taken by a non-cancelled Appointment on that date.
    """
    weekday_code = target_date.strftime("%a").lower()  # 'mon', 'tue', ...
    schedule_windows = doctor.time_slots.filter(weekday=weekday_code)

    all_slots = []
    for window in schedule_windows:
        for slot in window.hourly_slots():
            if slot not in all_slots:
                all_slots.append(slot)

    booked = set(
        Appointment.objects.filter(doctor=doctor, appointment_date=target_date)
        .exclude(status="cancelled")
        .values_list("time_slot", flat=True)
    )

    available = [s for s in all_slots if s not in booked]
    booked_from_schedule = [s for s in all_slots if s in booked]
    return sorted(available), sorted(booked_from_schedule)


class Patient(models.Model):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True, null=True)
    age = models.PositiveIntegerField(blank=True, null=True)
    gender = models.CharField(
        max_length=10,
        choices=[("M", "Male"), ("F", "Female"), ("O", "Other")],
        blank=True,
    )
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.phone})"


class Appointment(models.Model):
    patient_name = models.CharField(max_length=150)
    patient_phone = models.CharField(max_length=15)
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="appointments")
    appointment_date = models.DateField()
    time_slot = models.CharField(max_length=20, help_text="Format HH:MM-HH:MM, validated against doctor's schedule")
    consultation_reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-appointment_date", "time_slot"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "appointment_date", "time_slot"],
                condition=~models.Q(status="cancelled"),
                name="unique_active_doctor_slot",
            )
        ]

    def __str__(self):
        return f"{self.patient_name} -> {self.doctor.name} on {self.appointment_date} {self.time_slot}"

    def time_slot_display(self):
        """Render '09:00-10:00' as '09:00 AM - 10:00 AM'."""
        import datetime as _dt

        try:
            start_str, end_str = self.time_slot.split("-")
            start = _dt.datetime.strptime(start_str, "%H:%M").strftime("%I:%M %p").lstrip("0")
            end = _dt.datetime.strptime(end_str, "%H:%M").strftime("%I:%M %p").lstrip("0")
            return f"{start} - {end}"
        except (ValueError, AttributeError):
            return self.time_slot


class MedicalReport(models.Model):
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="reports", blank=True, null=True
    )
    appointment = models.ForeignKey(
        Appointment, on_delete=models.CASCADE, related_name="reports", blank=True, null=True
    )
    title = models.CharField(max_length=200)
    report_file = models.FileField(upload_to="medical_reports/", blank=True, null=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

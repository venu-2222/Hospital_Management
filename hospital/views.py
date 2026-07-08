from datetime import datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.db.models import Q
from django.utils import timezone

from .models import (
    Doctor,
    DoctorTimeSlot,
    Appointment,
    DEPARTMENT_CHOICES,
    get_slots_for_doctor_on_date,
)
from .forms import AppointmentForm, DoctorForm, DoctorTimeSlotForm


def home(request):
    context = {
        "doctors_count": Doctor.objects.filter(is_active=True).count(),
        "appointments_count": Appointment.objects.count(),
        "departments": DEPARTMENT_CHOICES,
    }
    return render(request, "hospital/home.html", context)


def doctor_list(request):
    query = request.GET.get("q", "")
    department = request.GET.get("department", "")

    doctors = Doctor.objects.filter(is_active=True)
    if query:
        doctors = doctors.filter(Q(name__icontains=query) | Q(specialization__icontains=query))
    if department:
        doctors = doctors.filter(department=department)

    context = {
        "doctors": doctors,
        "departments": DEPARTMENT_CHOICES,
        "query": query,
        "selected_department": department,
    }
    return render(request, "hospital/doctor_list.html", context)


def doctor_search_ajax(request):
    """Powers instant, no-reload search + department filtering on the doctor list page."""
    query = request.GET.get("q", "")
    department = request.GET.get("department", "")

    doctors = Doctor.objects.filter(is_active=True)
    if query:
        doctors = doctors.filter(Q(name__icontains=query) | Q(specialization__icontains=query))
    if department:
        doctors = doctors.filter(department=department)

    data = [
        {
            "id": d.id,
            "name": d.name,
            "department": d.get_department_display(),
            "specialization": d.specialization,
            "fee": str(d.consultation_fee),
            "days": ", ".join(d.available_days_list()),
        }
        for d in doctors
    ]
    return JsonResponse({"doctors": data})


def get_available_slots(request):
    """Returns the doctor's truly-free slots for a given date: derived from their
    working-hours schedule (DoctorTimeSlot) minus anything already booked.
    Occupied slots are never included in `available_slots` -- the frontend only
    ever renders what's returned here, so an occupied slot simply won't show up.
    """
    doctor_id = request.GET.get("doctor_id")
    date_str = request.GET.get("date")

    if not doctor_id or not date_str:
        return JsonResponse({"available_slots": [], "booked_slots": [], "has_schedule": False})

    doctor = get_object_or_404(Doctor, id=doctor_id)
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"error": "Invalid date format"}, status=400)

    available, booked = get_slots_for_doctor_on_date(doctor, target_date)
    has_schedule = doctor.time_slots.filter(weekday=target_date.strftime("%a").lower()).exists()

    return JsonResponse(
        {
            "available_slots": available,
            "booked_slots": booked,
            "has_schedule": has_schedule,
        }
    )


def book_appointment(request, doctor_id=None):
    initial = {"doctor": doctor_id} if doctor_id else {}

    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Appointment booked successfully! Your appointment is pending confirmation.",
            )
            return redirect("patient_dashboard")
        messages.error(request, "Please correct the errors below.")
    else:
        form = AppointmentForm(initial=initial)

    return render(
        request,
        "hospital/appointment_form.html",
        {"form": form, "doctors": Doctor.objects.filter(is_active=True)},
    )


def patient_dashboard(request):
    phone = request.GET.get("phone", "").strip()
    upcoming = previous = None

    if phone:
        today = timezone.localdate()
        appointments = Appointment.objects.filter(patient_phone=phone).select_related("doctor")
        upcoming = appointments.filter(appointment_date__gte=today).exclude(
            status__in=["cancelled", "completed"]
        )
        previous = appointments.exclude(id__in=upcoming.values_list("id", flat=True))

    return render(
        request,
        "hospital/patient_dashboard.html",
        {"phone": phone, "upcoming": upcoming, "previous": previous},
    )


@staff_member_required
def manage_appointments(request):
    status_filter = request.GET.get("status", "")
    appointments = Appointment.objects.select_related("doctor").all()
    if status_filter:
        appointments = appointments.filter(status=status_filter)
    return render(
        request,
        "hospital/manage_appointments.html",
        {"appointments": appointments, "status_filter": status_filter},
    )


@staff_member_required
def update_appointment_status(request, appointment_id, new_status):
    appointment = get_object_or_404(Appointment, id=appointment_id)
    valid_statuses = {"pending", "confirmed", "completed", "cancelled"}
    if new_status in valid_statuses:
        appointment.status = new_status
        appointment.save()
        messages.success(request, f"Appointment for {appointment.patient_name} marked as {new_status}.")
    return redirect("manage_appointments")


# ---------------------------------------------------------------------------
# Doctor CRUD (admin dashboard) -- add / edit / deactivate doctors
# ---------------------------------------------------------------------------
@staff_member_required
def manage_doctors(request):
    doctors = Doctor.objects.all().order_by("name")
    return render(request, "hospital/manage_doctors.html", {"doctors": doctors})


@staff_member_required
def doctor_add(request):
    if request.method == "POST":
        form = DoctorForm(request.POST)
        if form.is_valid():
            doctor = form.save()
            messages.success(request, f"Dr. {doctor.name} added successfully.")
            return redirect("doctor_schedule", doctor_id=doctor.id)
    else:
        form = DoctorForm()
    return render(request, "hospital/doctor_form.html", {"form": form, "is_edit": False})


@staff_member_required
def doctor_edit(request, doctor_id):
    doctor = get_object_or_404(Doctor, id=doctor_id)
    if request.method == "POST":
        form = DoctorForm(request.POST, instance=doctor)
        if form.is_valid():
            form.save()
            messages.success(request, f"Dr. {doctor.name} updated successfully.")
            return redirect("manage_doctors")
    else:
        form = DoctorForm(instance=doctor)
    return render(request, "hospital/doctor_form.html", {"form": form, "is_edit": True, "doctor": doctor})


@staff_member_required
def doctor_delete(request, doctor_id):
    doctor = get_object_or_404(Doctor, id=doctor_id)
    if request.method == "POST":
        name = doctor.name
        doctor.delete()
        messages.success(request, f"Dr. {name} was removed.")
        return redirect("manage_doctors")
    return render(request, "hospital/doctor_confirm_delete.html", {"doctor": doctor})


# ---------------------------------------------------------------------------
# Doctor schedule (working-hours) management -- this is what drives which
# time slots show up (or don't) on the booking page.
# ---------------------------------------------------------------------------
@staff_member_required
def doctor_schedule(request, doctor_id):
    doctor = get_object_or_404(Doctor, id=doctor_id)

    if request.method == "POST":
        form = DoctorTimeSlotForm(request.POST)
        if form.is_valid():
            slot = form.save(commit=False)
            slot.doctor = doctor
            slot.save()
            messages.success(request, "Working hours added.")
            return redirect("doctor_schedule", doctor_id=doctor.id)
    else:
        form = DoctorTimeSlotForm()

    schedule = doctor.time_slots.all()
    return render(
        request,
        "hospital/doctor_schedule.html",
        {"doctor": doctor, "form": form, "schedule": schedule},
    )


@staff_member_required
def doctor_timeslot_delete(request, doctor_id, slot_id):
    slot = get_object_or_404(DoctorTimeSlot, id=slot_id, doctor_id=doctor_id)
    slot.delete()
    messages.success(request, "Working-hours entry removed.")
    return redirect("doctor_schedule", doctor_id=doctor_id)

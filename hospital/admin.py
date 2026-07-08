from django.contrib import admin
from .models import Doctor, DoctorTimeSlot, Patient, Appointment, MedicalReport


class DoctorTimeSlotInline(admin.TabularInline):
    model = DoctorTimeSlot
    extra = 1


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "specialization", "consultation_fee", "is_active")
    list_filter = ("department", "is_active")
    search_fields = ("name", "specialization")
    list_editable = ("is_active",)
    inlines = [DoctorTimeSlotInline]


@admin.register(DoctorTimeSlot)
class DoctorTimeSlotAdmin(admin.ModelAdmin):
    list_display = ("doctor", "weekday", "start_time", "end_time")
    list_filter = ("weekday", "doctor")


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email", "age", "gender")
    search_fields = ("name", "phone", "email")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("patient_name", "doctor", "appointment_date", "time_slot", "status", "created_at")
    list_filter = ("status", "doctor", "appointment_date")
    search_fields = ("patient_name", "patient_phone")
    actions = ["mark_confirmed", "mark_completed", "mark_cancelled"]
    date_hierarchy = "appointment_date"

    @admin.action(description="Mark selected appointments as Confirmed")
    def mark_confirmed(self, request, queryset):
        queryset.update(status="confirmed")

    @admin.action(description="Mark selected appointments as Completed")
    def mark_completed(self, request, queryset):
        queryset.update(status="completed")

    @admin.action(description="Mark selected appointments as Cancelled")
    def mark_cancelled(self, request, queryset):
        queryset.update(status="cancelled")


@admin.register(MedicalReport)
class MedicalReportAdmin(admin.ModelAdmin):
    list_display = ("title", "patient", "appointment", "created_at")
    search_fields = ("title",)

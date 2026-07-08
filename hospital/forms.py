from django import forms
from .models import Appointment, Doctor, DoctorTimeSlot, get_slots_for_doctor_on_date


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = [
            "patient_name",
            "patient_phone",
            "doctor",
            "appointment_date",
            "time_slot",
            "consultation_reason",
        ]
        widgets = {
            "appointment_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control", "id": "id_appointment_date"}
            ),
            "patient_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Full Name"}
            ),
            "patient_phone": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Phone Number"}
            ),
            "doctor": forms.Select(attrs={"class": "form-select", "id": "id_doctor"}),
            "time_slot": forms.HiddenInput(attrs={"id": "id_time_slot"}),
            "consultation_reason": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Reason for consultation",
                }
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        doctor = cleaned_data.get("doctor")
        date = cleaned_data.get("appointment_date")
        slot = cleaned_data.get("time_slot")

        if doctor and date and slot:
            available, _ = get_slots_for_doctor_on_date(doctor, date)
            is_own_unchanged_slot = (
                self.instance.pk
                and self.instance.time_slot == slot
                and self.instance.doctor_id == doctor.id
                and self.instance.appointment_date == date
            )
            if not is_own_unchanged_slot and slot not in available:
                raise forms.ValidationError(
                    "That time slot isn't available anymore \u2014 the doctor may be occupied "
                    "or that slot falls outside their working hours. Please pick another slot."
                )
        return cleaned_data


class DoctorForm(forms.ModelForm):
    class Meta:
        model = Doctor
        fields = ["name", "department", "specialization", "consultation_fee", "available_days", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Anita Rao"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "specialization": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Interventional Cardiology"}),
            "consultation_fee": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "available_days": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "mon,tue,wed,thu,fri"}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class DoctorTimeSlotForm(forms.ModelForm):
    class Meta:
        model = DoctorTimeSlot
        fields = ["weekday", "start_time", "end_time"]
        widgets = {
            "weekday": forms.Select(attrs={"class": "form-select"}),
            "start_time": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "end_time": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("start_time")
        end = cleaned_data.get("end_time")
        if start and end and start >= end:
            raise forms.ValidationError("Start time must be earlier than end time.")
        return cleaned_data

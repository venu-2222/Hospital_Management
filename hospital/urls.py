from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("doctors/", views.doctor_list, name="doctor_list"),
    path("doctors/search/", views.doctor_search_ajax, name="doctor_search_ajax"),
    path("appointments/available-slots/", views.get_available_slots, name="get_available_slots"),
    path("appointments/book/", views.book_appointment, name="book_appointment"),
    path("appointments/book/<int:doctor_id>/", views.book_appointment, name="book_appointment_doctor"),
    path("dashboard/", views.patient_dashboard, name="patient_dashboard"),
    path("manage/appointments/", views.manage_appointments, name="manage_appointments"),
    path(
        "manage/appointments/<int:appointment_id>/<str:new_status>/",
        views.update_appointment_status,
        name="update_appointment_status",
    ),
    # Doctor CRUD
    path("manage/doctors/", views.manage_doctors, name="manage_doctors"),
    path("manage/doctors/add/", views.doctor_add, name="doctor_add"),
    path("manage/doctors/<int:doctor_id>/edit/", views.doctor_edit, name="doctor_edit"),
    path("manage/doctors/<int:doctor_id>/delete/", views.doctor_delete, name="doctor_delete"),
    # Doctor working-hours / schedule management
    path("manage/doctors/<int:doctor_id>/schedule/", views.doctor_schedule, name="doctor_schedule"),
    path(
        "manage/doctors/<int:doctor_id>/schedule/<int:slot_id>/delete/",
        views.doctor_timeslot_delete,
        name="doctor_timeslot_delete",
    ),
]

from django.urls import path
from . import views

app_name = 'leave_management'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('apply/', views.apply_leave, name='apply_leave'),
    path('my-leaves/', views.my_leaves, name='my_leaves'),
    path('attendance/', views.student_view_attendance, name='student_view_attendance'),
    path('attendance/report/', views.attendance_report, name='attendance_report'),
    path("hod/requests/", views.hod_leave_requests, name="hod_leave_requests"),
    path("hod/requests/<int:pk>/action/", views.hod_leave_action, name="hod_leave_action"),


]

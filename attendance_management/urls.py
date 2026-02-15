from django.urls import path
from . import views

app_name = 'attendance_management'

urlpatterns = [
    path('select/', views.select_subject_date, name='select_subject_date'),
    path('mark/<int:subject_id>/<str:date>/', views.mark_attendance, name='mark_attendance'),
    path('report/<int:subject_id>/<str:date>/', views.attendance_report, name='attendance_report'),
    path('view/', views.view_attendance, name='view_attendance'),
]


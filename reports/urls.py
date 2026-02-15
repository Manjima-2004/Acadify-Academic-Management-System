from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path('', views.hod_reports_home, name='hod_reports'),

    path('attendance/', views.attendance_report_view, name='attendance_html'),
    path('leave/', views.leave_report_view, name='leave_html'),

    # Exports
    path('attendance/export/pdf/', views.attendance_export_pdf, name='attendance_export_pdf'),
    path('attendance/export/excel/', views.attendance_export_excel, name='attendance_export_excel'),
    path('leave/export/pdf/', views.leave_export_pdf, name='leave_export_pdf'),
    path('leave/export/excel/', views.leave_export_excel, name='leave_export_excel'),

    # APIs (JSON)
    path('api/attendance/', views.attendance_report_api, name='attendance_api'),
    path('api/leave/', views.leave_report_api, name='leave_api'),
]

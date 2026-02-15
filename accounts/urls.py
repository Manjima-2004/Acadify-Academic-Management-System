from django.urls import path
from . import views


urlpatterns = [
    path('', views.home, name='home'),

    # Authentication
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Program Management
    path('programs/', views.program_list, name='program_list'),
    path('programs/add/', views.add_program, name='add_program'),
    path('programs/delete/<int:program_id>/', views.delete_program, name='delete_program'),

    # Subject Management
    path('subjects/', views.subject_list, name='subject_list'),
    path('subjects/add/', views.add_subject, name='add_subject'),
    path('subjects/delete/<int:subject_id>/', views.delete_subject, name='delete_subject'),

    # Faculty Assignment
    path('faculty/assign/', views.assign_faculty, name='assign_faculty'),

    # Teacher Assigned Subjects
    path('assigned-subjects/', views.teacher_assigned_subjects, name='teacher_assigned_subjects'),
    path('my-subjects/', views.my_subjects, name='my_subjects'),
    path('mark-attendance/', views.mark_attendance, name='mark_attendance'),
    path('view-attendance/', views.view_attendance, name='view_attendance'),
    path("leave/approve/<int:leave_id>/", views.approve_leave, name="approve_leave"),
    path("leave/reject/<int:leave_id>/", views.reject_leave, name="reject_leave"),
    path('students/overview/', views.student_overview, name='student_overview'),

    

]

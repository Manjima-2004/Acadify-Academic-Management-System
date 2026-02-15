from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from program_management.models import Subject
from user_management.models import Student
from .models import Attendance
from .forms import AttendanceForm
from datetime import datetime
from program_management.models import FacultyAssignment
from program_management.models import Program 



@login_required
def select_subject_date(request):
    # Only staff (teachers) can access
    if not hasattr(request.user, 'staff_profile'):
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    if request.method == "POST":
        form = AttendanceForm(request.POST)
        if form.is_valid():
            subject = form.cleaned_data['subject']
            selected_date = form.cleaned_data['date']
            return redirect('attendance_management:mark_attendance', subject_id=subject.id, date=selected_date)
    else:
        form = AttendanceForm()

    return render(request, 'attendance/select_subject_date.html', {'form': form})

@login_required
def mark_attendance(request, subject_id, date):
    # Convert date string to date object
    date = datetime.strptime(date, '%Y-%m-%d').date()

    # Get selected subject
    subject = get_object_or_404(Subject, id=subject_id)

    # Students in same program & semester as subject
    students = Student.objects.filter(program=subject.program, semester=subject.semester).select_related('user', 'program')

    if request.method == "POST":
        for student in students:
            status = request.POST.get(f'status_{student.id}')
            if status:
                Attendance.objects.update_or_create(
                    student=student.user,
                    subject=subject,
                    date=date,
                    defaults={'status': status, 'marked_by': request.user}
                )

                # ✅ EMAIL RULE: Send only if Absent AND No approved leave
                if status == "Absent" and student.guardian_email:

                    from leave_management.models import LeaveRequest

                    has_approved_leave = LeaveRequest.objects.filter(
                        student=student.user,
                        status="Approved",
                        start_date__lte=date,
                        end_date__gte=date
                    ).exists()

                    if not has_approved_leave:
                        send_mail(
                            subject="Absence Alert",
                            message=(
                                f"{student.user.get_full_name() or student.user.username} "
                                f"was absent on {date} for {subject.name}.\n"
                                f"This absence is NOT covered by an approved leave."
                            ),
                            from_email='no-reply@acadify.com',
                            recipient_list=[student.guardian_email],
                            fail_silently=True,
                        )

        messages.success(request, f'Attendance for {subject.name} on {date} saved successfully!')
        return redirect('attendance_management:mark_attendance', subject_id=subject.id, date=date)

    # Fetch attendance records for this subject & date
    attendance_qs = Attendance.objects.filter(subject=subject, date=date).select_related('student')

    # Build a list of summary dicts
    attendance_summary = []
    student_map = {s.user_id: s for s in students}

    for rec in attendance_qs:
        stu = student_map.get(rec.student_id)
        if stu:
            attendance_summary.append({
                'roll_number': stu.roll_number or '—',
                'name': stu.user.get_full_name() or stu.user.username,
                'program': stu.program.name if stu.program else '—',
                'semester': stu.semester,
                'status': rec.status,
            })
        else:
            attendance_summary.append({
                'roll_number': getattr(rec.student, 'student.roll_number', '—'),
                'name': rec.student.get_full_name() or rec.student.username,
                'program': '—',
                'semester': '—',
                'status': rec.status,
            })

    return render(request, 'attendance/mark_attendance.html', {
        'students': students,
        'subject': subject,
        'date': date,
        'attendance_summary': attendance_summary,
    })



@login_required
def attendance_report(request, subject_id, date):
    subject = get_object_or_404(Subject, id=subject_id)
    attendance_records = Attendance.objects.filter(subject=subject, date=date).select_related('student', 'subject')

    return render(request, 'attendance/attendance_report.html', {
        'subject': subject,
        'date': date,
        'attendance_records': attendance_records
    })

@login_required
def view_attendance(request):
    user_profile = getattr(request.user, "userprofile", None)

    if not user_profile or user_profile.role != "Teacher":
        messages.error(request, "Access denied.")
        return redirect("dashboard")

    selected_subject_id = request.GET.get("subject")
    selected_date = request.GET.get("date")
    selected_program_id = request.GET.get("program")

    # Get all subjects assigned to this teacher
    assigned_subjects = FacultyAssignment.objects.filter(teacher=user_profile)
    assigned_subject_ids = assigned_subjects.values_list("subject_id", flat=True)

    # Base queryset
    attendance_qs = Attendance.objects.filter(subject_id__in=assigned_subject_ids)

    # Show table only when filter applied
    filter_applied = any([selected_subject_id, selected_date, selected_program_id])

    if selected_subject_id:
        attendance_qs = attendance_qs.filter(subject_id=selected_subject_id)
    if selected_date:
        attendance_qs = attendance_qs.filter(date=selected_date)
    if selected_program_id:
        attendance_qs = attendance_qs.filter(subject__program_id=selected_program_id)

    attendance_data = {}
    if filter_applied:
        for record in attendance_qs.select_related("student", "subject"):
            key = (record.subject.name, record.date)
            attendance_data.setdefault(key, []).append(record)

    context = {
        "attendance_data": attendance_data if filter_applied else None,
        "assigned_subjects": assigned_subjects,
        "selected_subject_id": selected_subject_id,
        "selected_date": selected_date,
        "selected_program_id": selected_program_id,
        "programs": Program.objects.all(),  # 👈 add program list
        "filter_applied": filter_applied,
    }
    return render(request, "attendance/view_attendance.html", context)

@property
def semester(self):
    return self.subject.semester

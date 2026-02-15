from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponseForbidden
from django.db.models import Count, Q
from django.core.mail import send_mail
from django.conf import settings

from .models import LeaveRequest
from .forms import LeaveRequestForm
from program_management.models import Department
from user_management.models import Student
from attendance_management.models import Attendance


# =============================
# HELPERS
# =============================
def _ensure_student(user):
    try:
        return hasattr(user, 'userprofile') and user.userprofile.role == 'Student'
    except Exception:
        return False


def student_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not _ensure_student(request.user):
            return HttpResponseForbidden("Students only.")
        return view_func(request, *args, **kwargs)
    return login_required(wrapper)


# =============================
# STUDENT VIEWS
# =============================
@student_required
def dashboard(request):
    user = request.user
    pending = LeaveRequest.objects.filter(student=user, status='Pending').count()
    approved = LeaveRequest.objects.filter(student=user, status='Approved').count()
    rejected = LeaveRequest.objects.filter(student=user, status='Rejected').count()

    return render(request, 'leave_management/dashboard.html', {
        'pending': pending,
        'approved': approved,
        'rejected': rejected,
    })


@student_required
def apply_leave(request):
    if request.method == 'POST':
        form = LeaveRequestForm(request.POST)
        if form.is_valid():
            lr = form.save(commit=False)
            lr.student = request.user
            lr.save()
            messages.success(request, "Leave request submitted successfully.")
            return redirect('leave_management:my_leaves')
    else:
        form = LeaveRequestForm()

    return render(request, 'leave_management/apply_leave.html', {'form': form})


@student_required
def my_leaves(request):
    leaves = LeaveRequest.objects.filter(student=request.user).order_by('-applied_at')
    return render(request, 'leave_management/my_leaves.html', {'leaves': leaves})


@student_required
def student_view_attendance(request):
    attendance_records = (
        Attendance.objects.filter(student=request.user)
        .select_related('subject')
        .order_by('-date')
    )

    return render(request, 'leave_management/student_view_attendance.html', {
        'attendance_records': attendance_records
    })


@student_required
def attendance_report(request):
    user = request.user
    agg = (
        Attendance.objects.filter(student=user)
        .values('subject__id', 'subject__name')
        .annotate(
            total=Count('id'),
            present=Count('id', filter=Q(status='Present'))
        )
        .order_by('subject__name')
    )

    report = []
    for row in agg:
        total = row['total']
        present = row['present']
        pct = round((present / total) * 100, 1) if total else 0
        report.append({
            'subject_name': row['subject__name'],
            'total': total,
            'present': present,
            'percentage': pct,
        })

    return render(request, 'leave_management/attendance_report.html', {'report': report})


# =============================
# ✅ HOD — VIEW ALL LEAVE REQUESTS
# =============================
@login_required
def hod_leave_requests(request):
    user_profile = request.user.userprofile

    if not getattr(user_profile, "is_hod", False):
        return HttpResponseForbidden("Access denied.")

    department = Department.objects.filter(hod=user_profile).first()

    if not department:
        messages.error(request, "No department assigned.")
        return redirect("dashboard")

    # ✅ fetch all students in this department
    students_in_dept = Student.objects.filter(program__department=department).values_list("user", flat=True)

    # ✅ fetch leave requests of those students
    leave_requests = LeaveRequest.objects.filter(student__in=students_in_dept)

    return render(request, "leave_management/hod_leave_requests.html", {
        "leave_requests": leave_requests
    })


# =============================
# ✅ HOD — APPROVE / REJECT
# =============================
@login_required
def hod_leave_action(request, pk):
    user_profile = request.user.userprofile

    if request.method != "POST" or not getattr(user_profile, "is_hod", False):
        messages.error(request, "Invalid request.")
        return redirect("leave_management:hod_leave_requests")

    leave = get_object_or_404(LeaveRequest, id=pk)

    action = request.POST.get("action")
    admin_note = request.POST.get("admin_comment", "").strip()  # ✅ get note

    if action == "approve":
        leave.status = "Approved"
        msg = "approved"
    elif action == "reject":
        leave.status = "Rejected"
        msg = "rejected"
    else:
        messages.error(request, "Invalid action.")
        return redirect("leave_management:hod_leave_requests")

    # ✅ SAVE ADMIN NOTE
    leave.admin_comment = admin_note  
    leave.save()

    # ✅ SEND EMAIL
    student_email = leave.student.email
    student_name = leave.student.first_name or leave.student.username

    subject = f"Leave Request {msg.capitalize()}"
    message = (
        f"Hello {student_name},\n\n"
        f"Your leave request from {leave.start_date} to {leave.end_date} "
        f"has been {msg} by the HOD.\n\n"
        f"Admin Note: {admin_note if admin_note else 'No note provided'}\n\n"
        f"Regards,\nHOD"
    )

    send_mail(
        subject,
        message,
        settings.EMAIL_HOST_USER,
        [student_email],
        fail_silently=False,
    )

    messages.success(request, f"Leave {msg}. Email sent.")
    return redirect("leave_management:hod_leave_requests")

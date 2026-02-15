from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User

# Models
from user_management.models import Student, Staff
from .models import UserProfile
from program_management.models import Program, Department, Subject, FacultyAssignment
from attendance_management.models import Attendance
from leave_management.models import LeaveRequest

# Forms
from .forms import ProgramForm, SubjectForm



# -------------------------------
# LOGIN / LOGOUT / HOME
# -------------------------------
def home(request):
    return render(request, 'accounts/home.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'accounts/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard(request):
    user_profile = getattr(request.user, "userprofile", None)
    role = user_profile.role if user_profile else "Unknown"

    context = {
        "user": request.user,
        "role": role,
    }

    # ---------------------------------
    # OFFICE STAFF DASHBOARD
    # ---------------------------------
    if role == "OfficeStaff":
        departments = Department.objects.all()
        programs = Program.objects.all()
        selected_program_id = request.GET.get("program")
        selected_semester = request.GET.get("semester")

        students = Student.objects.select_related("program__department")

        if selected_program_id:
            students = students.filter(program_id=selected_program_id)
        if selected_semester:
            students = students.filter(semester=selected_semester)

        context.update({
            "departments": departments,
            "programs": programs,
            "students": students,
            "selected_program_id": int(selected_program_id) if selected_program_id else None,
            "selected_semester": selected_semester,
        })
        return render(request, "accounts/office_dashboard.html", context)

    # ---------------------------------
    # HOD DASHBOARD
    # ---------------------------------
    elif user_profile and getattr(user_profile, "is_hod", False):
        department = Department.objects.filter(hod=user_profile).first()

        if not department:
            messages.error(request, "No department assigned to your HOD profile.")
            return redirect('dashboard')

        teachers = UserProfile.objects.filter(department=department, role='Teacher')

        # Students in HOD's department (user ids)
        students_in_dept_user_ids = Student.objects.filter(
            program__department=department
        ).values_list('user_id', flat=True)

        # NOTE: If LeaveRequest.student -> User, keep this filter.
        # If LeaveRequest.student -> Student, use: student__user_id__in=students_in_dept_user_ids
        leave_requests = LeaveRequest.objects.filter(student_id__in=students_in_dept_user_ids)

        context.update({
            "department": department.name,
            "teachers": teachers,
            "leave_requests": leave_requests,
        })
        return render(request, "accounts/hod_dashboard.html", context)

    # ---------------------------------
    # TEACHER DASHBOARD
    # ---------------------------------
    elif role == "Teacher":
        assigned_subjects = FacultyAssignment.objects.filter(teacher=user_profile)
        context.update({"assigned_subjects": assigned_subjects})
        return render(request, "accounts/teacher_dashboard.html", context)

    # ---------------------------------
    # ADMIN DASHBOARD
    # ---------------------------------
    elif role == "Admin":
        return render(request, "accounts/admin_dashboard.html", context)

    # ---------------------------------
    # STUDENT DASHBOARD
    # ---------------------------------
    else:
        return render(request, "accounts/student_dashboard.html", context)

# -------------------------------
# TEACHER — VIEW ASSIGNED SUBJECTS PAGE
# -------------------------------
@login_required
def teacher_assigned_subjects(request):
    user = request.user
    user_profile = getattr(user, "userprofile", None)

    if not user_profile or user_profile.role != 'Teacher':
        messages.error(request, "Only teachers can view assigned subjects.")
        return redirect('home')

    assigned_subjects = (
        FacultyAssignment.objects
        .filter(teacher=user_profile)   # ✅ works now
        .select_related('subject__program')
    )

    context = {
        'assigned_subjects': assigned_subjects,
        'teacher': user_profile,
    }
    return render(request, 'accounts/teacher_assigned_subjects.html', context)



# -------------------------------
# PROGRAM MANAGEMENT (Admin)
# -------------------------------
@login_required
def program_list(request):
    programs = Program.objects.all()
    return render(request, 'accounts/program_list.html', {'programs': programs})


@login_required
def add_program(request):
    if request.method == 'POST':
        form = ProgramForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Program added successfully.')
            return redirect('program_list')
    else:
        form = ProgramForm()
    return render(request, 'accounts/add_program.html', {'form': form})


@login_required
def delete_program(request, program_id):
    program = get_object_or_404(Program, id=program_id)
    program.delete()
    messages.success(request, 'Program deleted successfully.')
    return redirect('program_list')


# ---------------------------------
# SUBJECT MANAGEMENT (Admin / HOD)
# ---------------------------------
@login_required
def subject_list(request):
    subjects = Subject.objects.all()
    return render(request, 'accounts/subject_list.html', {'subjects': subjects})


@login_required
def add_subject(request):
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject added successfully.')
            return redirect('subject_list')
    else:
        form = SubjectForm()
    return render(request, 'accounts/add_subject.html', {'form': form})


@login_required
def delete_subject(request, subject_id):
    subject = get_object_or_404(Subject, id=subject_id)
    subject.delete()
    messages.success(request, 'Subject deleted successfully.')
    return redirect('subject_list')


# ---------------------------------
# ASSIGN FACULTY TO SUBJECT (HOD)
# ---------------------------------
@login_required
def assign_faculty(request):
    """Allows HOD to assign subjects to teachers."""
    user_profile = getattr(request.user, "userprofile", None)

    if not user_profile or not user_profile.is_hod:
        messages.error(request, "Access denied. Only HODs can assign subjects.")
        return redirect('dashboard')

    subjects = Subject.objects.all()
    teachers = UserProfile.objects.filter(role='Teacher')

    if request.method == 'POST':
        subject_id = request.POST.get('subject_id')
        teacher_id = request.POST.get('teacher_id')

        if subject_id and teacher_id:
            subject = get_object_or_404(Subject, id=subject_id)
            teacher_profile = get_object_or_404(UserProfile, id=teacher_id)

            FacultyAssignment.objects.update_or_create(
                subject=subject,
                defaults={'teacher': teacher_profile, 'assigned_by': user_profile}
            )

            messages.success(
                request,
                f"{teacher_profile.user.username} assigned to {subject.name} successfully."
            )
            return redirect('assign_faculty')
        else:
            messages.error(request, "Please select both a subject and a teacher.")

    return render(request, 'accounts/assign_faculty.html', {
        'subjects': subjects,
        'teachers': teachers,
    })


@login_required
def my_subjects(request):
    # Get current teacher’s profile
    teacher_profile = request.user.userprofile

    # Filter subjects assigned to this teacher
    assigned_subjects = FacultyAssignment.objects.filter(teacher=teacher_profile)

    return render(request, 'accounts/my_subjects.html', {
        'assigned_subjects': assigned_subjects
    })


@login_required
def view_attendance(request):
    user_profile = getattr(request.user, "userprofile", None)

    if not user_profile or user_profile.role != "Teacher":
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    # Get subjects assigned to this teacher
    assigned_subjects = FacultyAssignment.objects.filter(teacher=user_profile)

    # Fetch attendance entries for subjects taught by this teacher
    attendance_records = Attendance.objects.filter(
        subject__in=[a.subject for a in assigned_subjects]
    ).select_related('student__program', 'subject')

    context = {
        "attendance_records": attendance_records,
    }
    return render(request, "accounts/view_attendance.html", context)


@login_required
def mark_attendance(request):
    """Page for teachers to mark attendance for their assigned subjects."""
    user_profile = getattr(request.user, "userprofile", None)

    if not user_profile or user_profile.role != "Teacher":
        messages.error(request, "Access denied.")
        return redirect('dashboard')

    # Fetch assigned subjects for the teacher
    assigned_subjects = FacultyAssignment.objects.filter(teacher=user_profile)

    # Just show a page with those subjects (like before)
    context = {
        "assigned_subjects": assigned_subjects,
    }

    return render(request, "accounts/mark_attendance.html", context)


@login_required
def approve_leave(request, leave_id):
    user_profile = request.user.userprofile
    if not user_profile.is_hod:
        messages.error(request, "Access denied.")
        return redirect("dashboard")

    leave = get_object_or_404(LeaveRequest, id=leave_id)
    leave.status = "Approved"
    leave.admin_comment = "Approved by HOD"
    leave.save()

    messages.success(request, "Leave approved successfully.")
    return redirect("dashboard")


@login_required
def reject_leave(request, leave_id):
    user_profile = request.user.userprofile
    if not user_profile.is_hod:
        messages.error(request, "Access denied.")
        return redirect("dashboard")

    leave = get_object_or_404(LeaveRequest, id=leave_id)
    leave.status = "Rejected"
    leave.admin_comment = "Rejected by HOD"
    leave.save()

    messages.warning(request, "Leave rejected.")
    return redirect("dashboard")

@login_required
def student_overview(request):
    user_profile = getattr(request.user, "userprofile", None)

    if not user_profile or user_profile.role != "OfficeStaff":
        messages.error(request, "Access denied.")
        return redirect("dashboard")

    programs = Program.objects.all()
    selected_program_id = request.GET.get("program")
    selected_semester = request.GET.get("semester")

    students = Student.objects.select_related("program__department")

    if selected_program_id:
        students = students.filter(program_id=selected_program_id)
    if selected_semester:
        students = students.filter(semester=selected_semester)

    return render(request, "accounts/student_overview.html", {
        "programs": programs,
        "students": students,
        "selected_program_id": int(selected_program_id) if selected_program_id else None,
        "selected_semester": selected_semester,
    })




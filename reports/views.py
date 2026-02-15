from datetime import date
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.http import JsonResponse, HttpResponseForbidden
from django.db.models import Q, Count
from django.utils.dateparse import parse_date

from accounts.models import UserProfile
from user_management.models import Student
from attendance_management.models import Attendance
from leave_management.models import LeaveRequest
from program_management.models import Program
from .forms import ReportFilterForm
from .utils import make_pdf, make_excel

def _ensure_hod(user):
    up = getattr(user, "userprofile", None)
    return bool(up and up.is_hod)

@login_required
def hod_reports_home(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Only HODs can access this page.")
    return render(request, "reports/hod_reports_home.html")

# ---------- common filtering helper ----------
def _filtered_students(program, semester):
    qs = Student.objects.all()
    if program:
        qs = qs.filter(program=program)
    if semester:
        qs = qs.filter(semester=semester)
    return qs

def _date_range(qs, start_date, end_date, field_name):
    if start_date:
        qs = qs.filter(**{f"{field_name}__gte": start_date})
    if end_date:
        qs = qs.filter(**{f"{field_name}__lte": end_date})
    return qs

# ---------- Attendance Report (HTML) ----------
@login_required
def attendance_report_view(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Only HODs can access this page.")

    form = ReportFilterForm(request.GET or None)
    context = {"form": form, "rows": [], "chart": {}}

    if form.is_valid():
        program = form.cleaned_data.get("program")
        semester = form.cleaned_data.get("semester")
        start_date = form.cleaned_data.get("start_date")
        end_date = form.cleaned_data.get("end_date")

        students = _filtered_students(program, semester)
        user_ids = students.values_list("user_id", flat=True)

        att_qs = Attendance.objects.filter(student_id__in=user_ids)
        att_qs = _date_range(att_qs, start_date, end_date, "date")

        # table rows
        rows = []
        for a in att_qs.select_related("student", "subject"):
            s = students.filter(user_id=a.student_id).first()  # to get roll/program/sem
            rows.append([
                getattr(s, "roll_number", "—"),
                a.student.get_full_name() or a.student.username,
                a.subject.code,
                a.subject.name,
                getattr(s, "program", None).name if getattr(s, "program", None) else "—",
                getattr(s, "semester", "—"),
                a.date,
                a.status
            ])

        # chart data (counts)
        agg = att_qs.values("status").annotate(c=Count("id"))
        present = next((x["c"] for x in agg if x["status"] == "Present"), 0)
        absent  = next((x["c"] for x in agg if x["status"] == "Absent"), 0)

        context.update({
            "rows": rows,
            "present_count": present,
            "absent_count": absent
        })

    return render(request, "reports/attendance_report.html", context)

# ---------- Leave Report (HTML) ----------
@login_required
def leave_report_view(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Only HODs can access this page.")

    form = ReportFilterForm(request.GET or None)
    context = {"form": form, "rows": [], "chart": {}}

    if form.is_valid():
        program = form.cleaned_data.get("program")
        semester = form.cleaned_data.get("semester")
        start_date = form.cleaned_data.get("start_date")
        end_date = form.cleaned_data.get("end_date")

        students = _filtered_students(program, semester)
        user_ids = students.values_list("user_id", flat=True)

        leave_qs = LeaveRequest.objects.filter(student_id__in=user_ids)
        leave_qs = _date_range(leave_qs, start_date, end_date, "applied_at")

        rows = []
        for l in leave_qs.select_related("student"):
            s = students.filter(user_id=l.student_id).first()
            rows.append([
                getattr(s, "roll_number", "—"),
                l.student.get_full_name() or l.student.username,
                getattr(s, "program", None).name if getattr(s, "program", None) else "—",
                getattr(s, "semester", "—"),
                l.start_date,
                l.end_date,
                l.status
            ])

        agg = leave_qs.values("status").annotate(c=Count("id"))
        cnt = {"Pending": 0, "Approved": 0, "Rejected": 0}
        for x in agg:
            cnt[x["status"]] = x["c"]

        context.update({
            "rows": rows,
            "leave_counts": cnt
        })

    return render(request, "reports/leave_report.html", context)

# ---------- API (JSON) ----------
@login_required
def attendance_report_api(request):
    if not _ensure_hod(request.user):
        return JsonResponse({"detail": "Forbidden"}, status=403)

    program_id = request.GET.get("program")
    semester = request.GET.get("semester")
    start_date = parse_date(request.GET.get("start_date") or "") if request.GET.get("start_date") else None
    end_date = parse_date(request.GET.get("end_date") or "") if request.GET.get("end_date") else None

    program = Program.objects.filter(id=program_id).first() if program_id else None
    students = _filtered_students(program, semester)
    user_ids = students.values_list("user_id", flat=True)

    qs = Attendance.objects.filter(student_id__in=user_ids)
    qs = _date_range(qs, start_date, end_date, "date")

    data = []
    for a in qs.select_related("student", "subject"):
        s = students.filter(user_id=a.student_id).first()
        data.append({
            "roll_number": getattr(s, "roll_number", None),
            "student": a.student.get_full_name() or a.student.username,
            "subject_code": a.subject.code,
            "subject_name": a.subject.name,
            "program": getattr(s.program, "name", None) if s and s.program else None,
            "semester": getattr(s, "semester", None),
            "date": a.date.isoformat(),
            "status": a.status
        })

    return JsonResponse({"results": data})

@login_required
def leave_report_api(request):
    if not _ensure_hod(request.user):
        return JsonResponse({"detail": "Forbidden"}, status=403)

    program_id = request.GET.get("program")
    semester = request.GET.get("semester")
    start_date = parse_date(request.GET.get("start_date") or "") if request.GET.get("start_date") else None
    end_date = parse_date(request.GET.get("end_date") or "") if request.GET.get("end_date") else None

    program = Program.objects.filter(id=program_id).first() if program_id else None
    students = _filtered_students(program, semester)
    user_ids = students.values_list("user_id", flat=True)

    qs = LeaveRequest.objects.filter(student_id__in=user_ids)
    qs = _date_range(qs, start_date, end_date, "applied_at")

    data = []
    for l in qs.select_related("student"):
        s = students.filter(user_id=l.student_id).first()
        data.append({
            "roll_number": getattr(s, "roll_number", None),
            "student": l.student.get_full_name() or l.student.username,
            "program": getattr(s.program, "name", None) if s and s.program else None,
            "semester": getattr(s, "semester", None),
            "start_date": l.start_date.isoformat(),
            "end_date": l.end_date.isoformat(),
            "status": l.status
        })
    return JsonResponse({"results": data})

# ---------- Exports ----------
@login_required
def attendance_export_pdf(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Forbidden")
    headers, rows = _attendance_table_data(request)
    return make_pdf("Attendance Report", headers, rows)

@login_required
def attendance_export_excel(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Forbidden")
    headers, rows = _attendance_table_data(request)
    return make_excel("attendance_report.xlsx", headers, rows)

@login_required
def leave_export_pdf(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Forbidden")
    headers, rows = _leave_table_data(request)
    return make_pdf("Leave Report", headers, rows)

@login_required
def leave_export_excel(request):
    if not _ensure_hod(request.user):
        return HttpResponseForbidden("Forbidden")
    headers, rows = _leave_table_data(request)
    return make_excel("leave_report.xlsx", headers, rows)

# helpers to reuse same table construction as HTML for exports
def _attendance_table_data(request):
    form = ReportFilterForm(request.GET or None)
    headers = ["Roll No", "Student", "Subject Code", "Subject Name", "Program", "Semester", "Date", "Status"]
    rows = []
    if form.is_valid():
        program = form.cleaned_data.get("program")
        semester = form.cleaned_data.get("semester")
        start_date = form.cleaned_data.get("start_date")
        end_date = form.cleaned_data.get("end_date")

        students = _filtered_students(program, semester)
        user_ids = students.values_list("user_id", flat=True)

        qs = Attendance.objects.filter(student_id__in=user_ids)
        qs = _date_range(qs, start_date, end_date, "date")

        for a in qs.select_related("student", "subject"):
            s = students.filter(user_id=a.student_id).first()
            rows.append([
                getattr(s, "roll_number", "—"),
                a.student.get_full_name() or a.student.username,
                a.subject.code,
                a.subject.name,
                getattr(s.program, "name", "—") if s and s.program else "—",
                getattr(s, "semester", "—"),
                a.date,
                a.status
            ])
    return headers, rows

def _leave_table_data(request):
    form = ReportFilterForm(request.GET or None)
    headers = ["Roll No", "Student", "Program", "Semester", "Start Date", "End Date", "Status"]
    rows = []
    if form.is_valid():
        program = form.cleaned_data.get("program")
        semester = form.cleaned_data.get("semester")
        start_date = form.cleaned_data.get("start_date")
        end_date = form.cleaned_data.get("end_date")

        students = _filtered_students(program, semester)
        user_ids = students.values_list("user_id", flat=True)

        qs = LeaveRequest.objects.filter(student_id__in=user_ids)
        qs = _date_range(qs, start_date, end_date, "applied_at")

        for l in qs.select_related("student"):
            s = students.filter(user_id=l.student_id).first()
            rows.append([
                getattr(s, "roll_number", "—"),
                l.student.get_full_name() or l.student.username,
                getattr(s.program, "name", "—") if s and s.program else "—",
                getattr(s, "semester", "—"),
                l.start_date,
                l.end_date,
                l.status
            ])
    return headers, rows

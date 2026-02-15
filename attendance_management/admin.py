from django.contrib import admin
from .models import Attendance

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'date', 'status', 'marked_by', 'created_at')
    list_filter = ('status', 'subject', 'date')
    search_fields = ('student__username', 'student__first_name', 'student__last_name')
    ordering = ('-date',)

from django import forms
from program_management.models import Subject
from .models import Attendance

class AttendanceForm(forms.Form):
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.all(),
        label="Select Subject",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label="Select Date"
    )

class MarkAttendanceForm(forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ['status']

from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import Student, Subject, Mark, Dataset


class LoginForm(AuthenticationForm):
    username = forms.CharField(widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'}))


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ['roll_no', 'full_name', 'class_name', 'section', 'email', 'phone', 'gender', 'date_of_birth', 'address', 'guardian_name', 'guardian_contact', 'status', 'admission_date']
        widgets = {
            'roll_no': forms.TextInput(attrs={'class': 'form-control'}),
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'class_name': forms.TextInput(attrs={'class': 'form-control'}),
            'section': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'gender': forms.Select(attrs={'class': 'form-select'}, choices=[('', '---'), ('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')]),
            'admission_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'date_of_birth': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'guardian_name': forms.TextInput(attrs={'class': 'form-control'}),
            'guardian_contact': forms.TextInput(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }


class MarkForm(forms.ModelForm):
    class Meta:
        model = Mark
        fields = ['student', 'subject', 'exam_name', 'marks_obtained', 'max_marks', 'attendance_percentage', 'teacher']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'subject': forms.Select(attrs={'class': 'form-select'}),
            'exam_name': forms.TextInput(attrs={'class': 'form-control'}),
            'marks_obtained': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'max_marks': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'attendance_percentage': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'teacher': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean(self):
        cleaned = super().clean()
        obtained = cleaned.get('marks_obtained')
        maximum = cleaned.get('max_marks')
        if obtained is not None and maximum is not None and obtained > maximum:
            self.add_error('marks_obtained', 'Obtained marks cannot exceed total marks.')
        return cleaned


class DatasetUploadForm(forms.ModelForm):
    class Meta:
        model = Dataset
        fields = ['file']
        widgets = {
            'file': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': '.csv'}),
        }

    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith('.csv'):
            raise forms.ValidationError('Please upload a .csv file.')
        if f.size > 10 * 1024 * 1024:
            raise forms.ValidationError('CSV files must be 10 MB or smaller.')
        return f


class PredictionInputForm(forms.Form):
    student = forms.ModelChoiceField(
        queryset=Student.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    attendance_percentage = forms.FloatField(
        min_value=0, max_value=100,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'})
    )
    previous_marks_percentage = forms.FloatField(
        min_value=0, max_value=100,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'})
    )


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['name']
        widgets = {'name': forms.TextInput(attrs={'class': 'form-control'})}

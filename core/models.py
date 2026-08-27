from django import VERSION as DJANGO_VERSION
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def _check_constraint(expression, name):
    keyword = 'condition' if DJANGO_VERSION >= (5, 1) else 'check'
    return models.CheckConstraint(**{keyword: expression, 'name': name})


class CustomUser(AbstractUser):
    """Extends Django's built-in user with a role used for access control."""
    ROLE_ADMIN = 'admin'
    ROLE_TEACHER = 'teacher'
    ROLE_STUDENT = 'student'
    ROLE_CHOICES = [
        (ROLE_ADMIN, 'Admin'),
        (ROLE_TEACHER, 'Teacher'),
        (ROLE_STUDENT, 'Student'),
    ]
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_STUDENT)

    def is_admin_role(self):
        return self.role == self.ROLE_ADMIN

    def is_teacher_role(self):
        return self.role == self.ROLE_TEACHER

    def is_student_role(self):
        return self.role == self.ROLE_STUDENT

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class Student(models.Model):
    """Student profile. Optionally linked to a login account."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='student_profile'
    )
    roll_no = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    class_name = models.CharField(max_length=50, blank=True)
    section = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    gender = models.CharField(max_length=10, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    guardian_name = models.CharField(max_length=150, blank=True)
    guardian_contact = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=20, choices=[('active', 'Active'), ('inactive', 'Inactive')], default='active')
    profile_image = models.ImageField(upload_to='students/', null=True, blank=True)
    admission_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['roll_no']

    def __str__(self):
        return f"{self.roll_no} - {self.full_name}"

    def average_marks_percentage(self):
        marks = self.marks.all()
        if not marks:
            return None
        total_obtained = sum(m.marks_obtained for m in marks)
        total_max = sum(m.max_marks for m in marks)
        if total_max == 0:
            return None
        return round((total_obtained / total_max) * 100, 2)

    def average_attendance(self):
        marks = self.marks.all()
        if not marks:
            return None
        values = [m.attendance_percentage for m in marks if m.attendance_percentage is not None]
        if not values:
            return None
        return round(sum(values) / len(values), 2)

    def overall_result(self, pass_mark=40):
        avg = self.average_marks_percentage()
        if avg is None:
            return None
        return 'Pass' if avg >= pass_mark else 'Fail'

    def risk_level(self, pass_mark=40, attendance_warning=75):
        average = self.average_marks_percentage()
        attendance = self.average_attendance()
        if average is None:
            return 'Unknown'
        if average < pass_mark or (attendance is not None and attendance < attendance_warning):
            return 'High'
        if average < pass_mark + 15 or (attendance is not None and attendance < attendance_warning + 10):
            return 'Medium'
        return 'Low'


class Subject(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Mark(models.Model):
    """A single exam/term record for a student in a subject."""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='marks')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='marks')
    exam_name = models.CharField(max_length=100, default='General')
    marks_obtained = models.FloatField(validators=[MinValueValidator(0)])
    max_marks = models.FloatField(default=100, validators=[MinValueValidator(0.01)])
    attendance_percentage = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='entered_marks')
    source_dataset = models.ForeignKey('Dataset', on_delete=models.SET_NULL, null=True, blank=True, related_name='marks')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            _check_constraint(models.Q(marks_obtained__gte=0), 'marks_non_negative'),
            _check_constraint(models.Q(marks_obtained__lte=models.F('max_marks')), 'marks_not_over_max'),
        ]

    def __str__(self):
        return f"{self.student.roll_no} - {self.subject.name}: {self.marks_obtained}/{self.max_marks}"

    def percentage(self):
        if self.max_marks:
            return round((self.marks_obtained / self.max_marks) * 100, 2)
        return None

    def result(self, pass_mark=40):
        pct = self.percentage()
        if pct is None:
            return None
        return 'Pass' if pct >= pass_mark else 'Fail'

    def clean(self):
        from django.core.exceptions import ValidationError
        super().clean()
        if self.max_marks is not None and self.marks_obtained is not None and self.marks_obtained > self.max_marks:
            raise ValidationError({'marks_obtained': 'Obtained marks cannot exceed total marks.'})


class Dataset(models.Model):
    """An uploaded CSV file of student performance data."""
    file = models.FileField(upload_to='datasets/')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    rows_imported = models.IntegerField(default=0)
    notes = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"Dataset #{self.pk} uploaded {self.uploaded_at:%Y-%m-%d %H:%M}"


class MLModelRun(models.Model):
    """Metadata about a trained machine learning model."""
    trained_at = models.DateTimeField(auto_now_add=True)
    trained_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    classifier_accuracy = models.FloatField(null=True, blank=True)
    regressor_r2_score = models.FloatField(null=True, blank=True)
    training_samples = models.IntegerField(default=0)
    classifier_path = models.CharField(max_length=255, blank=True)
    regressor_path = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    name = models.CharField(max_length=120, default='Student performance baseline')
    version = models.PositiveIntegerField(default=1)
    problem_type = models.CharField(max_length=20, default='classification')
    features = models.JSONField(default=list, blank=True)
    target = models.CharField(max_length=100, blank=True)
    metrics = models.JSONField(default=dict, blank=True)
    dataset = models.ForeignKey(Dataset, on_delete=models.SET_NULL, null=True, blank=True, related_name='model_runs')

    class Meta:
        ordering = ['-trained_at']

    def __str__(self):
        return f"Model run #{self.pk} ({self.trained_at:%Y-%m-%d %H:%M})"


class PredictionResult(models.Model):
    """Stores a prediction made for a student."""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='predictions')
    model_run = models.ForeignKey(MLModelRun, on_delete=models.SET_NULL, null=True)
    input_attendance = models.FloatField()
    input_previous_marks = models.FloatField()
    predicted_result = models.CharField(max_length=10)
    predicted_probability = models.FloatField(help_text="Probability of passing, 0-1")
    predicted_marks = models.FloatField()
    risk_level = models.CharField(max_length=20, default='Unknown')
    input_features = models.JSONField(default=dict, blank=True)
    model_version = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Prediction for {self.student.roll_no}: {self.predicted_result}"


class GradeScale(models.Model):
    grade = models.CharField(max_length=5, unique=True)
    minimum_percentage = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(100)])
    description = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ['-minimum_percentage']

    def __str__(self):
        return f'{self.grade} ({self.minimum_percentage:g}+)'


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=100, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['action', '-created_at'])]

    def __str__(self):
        return f'{self.action} at {self.created_at:%Y-%m-%d %H:%M}'

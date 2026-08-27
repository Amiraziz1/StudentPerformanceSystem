import json
import logging
from functools import wraps

import pandas as pd
from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.conf import settings

from . import ml_utils
from .chatbot import get_chatbot_reply
from .forms import (
    LoginForm, StudentForm, MarkForm, DatasetUploadForm,
    PredictionInputForm, SubjectForm,
)
from .models import (
    CustomUser, Student, Subject, Mark, Dataset, MLModelRun, PredictionResult, AuditLog,
)

PASS_MARK = getattr(settings, 'PASS_MARK_PERCENTAGE', 40)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Access control helpers
# ---------------------------------------------------------------------------

def role_required(*roles):
    """Decorator restricting a view to users with one of the given roles."""
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            if request.user.role not in roles:
                messages.error(request, "You don't have permission to access that page.")
                return redirect('post_login_redirect')
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


staff_required = role_required(CustomUser.ROLE_ADMIN, CustomUser.ROLE_TEACHER)
admin_required = role_required(CustomUser.ROLE_ADMIN)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def home(request):
    if request.user.is_authenticated:
        return redirect('post_login_redirect')
    return render(request, 'core/home.html')

class DevcastleLoginView(LoginView):
    template_name = 'registration/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        AuditLog.objects.create(user=self.request.user, action='login')
        return response


@login_required
def post_login_redirect(request):
    user = request.user
    if user.role == CustomUser.ROLE_ADMIN:
        return redirect('dashboard_admin')
    if user.role == CustomUser.ROLE_TEACHER:
        return redirect('dashboard_teacher')
    return redirect('dashboard_student')


def logout_view(request):
    if request.user.is_authenticated:
        AuditLog.objects.create(user=request.user, action='logout')
    auth_logout(request)
    return redirect('login')


# ---------------------------------------------------------------------------
# Dashboards
# ---------------------------------------------------------------------------

@role_required(CustomUser.ROLE_ADMIN)
def dashboard_admin(request):
    context = {
        'student_count': Student.objects.count(),
        'teacher_count': CustomUser.objects.filter(role=CustomUser.ROLE_TEACHER).count(),
        'dataset_count': Dataset.objects.count(),
        'latest_model': MLModelRun.objects.filter(is_active=True).first(),
        'recent_datasets': Dataset.objects.all()[:5],
    }
    return render(request, 'core/dashboard_admin.html', context)


@role_required(CustomUser.ROLE_TEACHER)
def dashboard_teacher(request):
    context = {
        'student_count': Student.objects.count(),
        'recent_marks': Mark.objects.select_related('student', 'subject')[:10],
    }
    return render(request, 'core/dashboard_teacher.html', context)


@role_required(CustomUser.ROLE_STUDENT)
def dashboard_student(request):
    student = getattr(request.user, 'student_profile', None)
    context = {'student': student}
    if student:
        context['marks'] = student.marks.select_related('subject').all()
        context['average'] = student.average_marks_percentage()
        context['attendance'] = student.average_attendance()
        context['result'] = student.overall_result(PASS_MARK)
        context['predictions'] = student.predictions.all()[:5]
    return render(request, 'core/dashboard_student.html', context)


@role_required(CustomUser.ROLE_TEACHER, CustomUser.ROLE_STUDENT)
def chatbot(request):
    history = request.session.get('chatbot_history', [])
    if request.method == 'POST':
        message = request.POST.get('message', '').strip()
        if message:
            history.append({'role': 'user', 'content': message[:1000]})
            history.append({
                'role': 'assistant',
                'content': get_chatbot_reply(message[:1000], request.user.role),
            })
            request.session['chatbot_history'] = history[-20:]
            history = request.session['chatbot_history']
        else:
            messages.error(request, 'Please enter a message first.')
    return render(request, 'core/chatbot.html', {'chat_history': history})


# ---------------------------------------------------------------------------
# Student management (admin & teacher)
# ---------------------------------------------------------------------------

@staff_required
def student_list(request):
    query = request.GET.get('q', '').strip()
    students = Student.objects.all()
    if query:
        students = students.filter(
            Q(roll_no__icontains=query) |
            Q(full_name__icontains=query) |
            Q(class_name__icontains=query)
        )
    return render(request, 'core/student_list.html', {'students': students, 'query': query})


@staff_required
def student_create(request):
    if request.method == 'POST':
        form = StudentForm(request.POST)
        if form.is_valid():
            student = form.save()
            AuditLog.objects.create(user=request.user, action='student_created', object_type='Student', object_id=student.pk)
            messages.success(request, 'Student added successfully.')
            return redirect('student_list')
    else:
        form = StudentForm()
    return render(request, 'core/student_form.html', {'form': form, 'title': 'Add Student'})


@staff_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            student = form.save()
            AuditLog.objects.create(user=request.user, action='student_updated', object_type='Student', object_id=student.pk)
            messages.success(request, 'Student updated successfully.')
            return redirect('student_list')
    else:
        form = StudentForm(instance=student)
    return render(request, 'core/student_form.html', {'form': form, 'title': 'Edit Student'})


@staff_required
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        student.status = 'inactive'
        student.save(update_fields=['status', 'updated_at'])
        AuditLog.objects.create(user=request.user, action='student_deactivated', object_type='Student', object_id=student.pk)
        messages.success(request, 'Student deleted.')
        return redirect('student_list')
    return render(request, 'core/student_confirm_delete.html', {'student': student})


@role_required(CustomUser.ROLE_ADMIN, CustomUser.ROLE_TEACHER, CustomUser.ROLE_STUDENT)
def student_detail(request, pk):
    if request.user.role == CustomUser.ROLE_STUDENT and getattr(request.user, 'student_profile', None) and request.user.student_profile.pk != pk:
        messages.error(request, 'You can only view your own student profile.')
        return redirect('dashboard_student')
    student = get_object_or_404(Student, pk=pk)
    marks = student.marks.select_related('subject').all()
    return render(request, 'core/student_detail.html', {
        'student': student,
        'marks': marks,
        'average': student.average_marks_percentage(),
        'attendance': student.average_attendance(),
        'result': student.overall_result(PASS_MARK),
    })


@staff_required
def mark_create(request):
    if request.method == 'POST':
        form = MarkForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Mark record added.')
            return redirect('student_list')
    else:
        form = MarkForm()
    if not Subject.objects.exists():
        messages.warning(request, 'No subjects exist yet — add one below first.')
    return render(request, 'core/mark_form.html', {'form': form})


@staff_required
def subject_create(request):
    if request.method == 'POST':
        form = SubjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Subject added.')
            return redirect('subject_list')
    else:
        form = SubjectForm()
    return render(request, 'core/subject_form.html', {'form': form})


@staff_required
def subject_list(request):
    return render(request, 'core/subject_list.html', {'subjects': Subject.objects.all()})


# ---------------------------------------------------------------------------
# Data Science: CSV upload, cleaning, statistics
# ---------------------------------------------------------------------------

REQUIRED_CSV_COLUMNS = {'roll_no', 'full_name', 'subject', 'marks_obtained', 'max_marks', 'attendance_percentage'}


@staff_required
def dataset_upload(request):
    if request.method == 'POST':
        form = DatasetUploadForm(request.POST, request.FILES)
        if form.is_valid():
            dataset = form.save(commit=False)
            dataset.uploaded_by = request.user
            dataset.save()
            try:
                summary = process_dataset(dataset)
                messages.success(
                    request,
                    f"Dataset processed: {summary['rows_imported']} rows imported, "
                    f"{summary['rows_dropped']} rows dropped during cleaning."
                )
                return redirect('dataset_summary', pk=dataset.pk)
            except Exception as exc:
                logger.exception('Dataset processing failed for dataset %s', dataset.pk)
                messages.error(request, f"Could not process file: {exc}")
    else:
        form = DatasetUploadForm()
    return render(request, 'core/dataset_upload.html', {
        'form': form,
        'required_columns': sorted(REQUIRED_CSV_COLUMNS),
        'recent_datasets': Dataset.objects.all()[:10],
    })


def process_dataset(dataset):
    """
    Reads the uploaded CSV, cleans it (drops empty rows, coerces numeric
    columns, drops out-of-range values), then creates/updates Student,
    Subject and Mark records from it.
    """
    df = pd.read_csv(dataset.file.path)
    df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]

    missing = REQUIRED_CSV_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required column(s): {', '.join(sorted(missing))}")

    rows_before = len(df)
    duplicate_rows = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()
    numeric_columns = [column for column in df.columns if pd.api.types.is_numeric_dtype(df[column])]
    categorical_columns = [column for column in df.columns if column not in numeric_columns]

    # --- Cleaning / preprocessing ---
    df = df.dropna(subset=['roll_no', 'full_name', 'subject'])
    for col in ['marks_obtained', 'max_marks', 'attendance_percentage']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df = df.dropna(subset=['marks_obtained', 'max_marks'])
    df['attendance_percentage'] = df['attendance_percentage'].fillna(df['attendance_percentage'].mean())
    df = df[(df['marks_obtained'] >= 0) & (df['marks_obtained'] <= df['max_marks'])]
    df = df[(df['attendance_percentage'] >= 0) & (df['attendance_percentage'] <= 100)]
    df['roll_no'] = df['roll_no'].astype(str).str.strip()
    df['full_name'] = df['full_name'].astype(str).str.strip()
    df['subject'] = df['subject'].astype(str).str.strip()
    df['class_name'] = df['class_name'].astype(str).str.strip() if 'class_name' in df.columns else ''

    rows_imported = 0
    with transaction.atomic():
        for _, row in df.iterrows():
            student, _ = Student.objects.update_or_create(
                roll_no=row['roll_no'],
                defaults={
                    'full_name': row['full_name'],
                    'class_name': row.get('class_name', '') or '',
                    'section': row.get('section', '') or '',
                }
            )
            subject, _ = Subject.objects.get_or_create(name=row['subject'])
            duplicate_mark = Mark.objects.filter(
                student=student,
                subject=subject,
                exam_name=row.get('exam_name', 'Imported') or 'Imported',
                marks_obtained=float(row['marks_obtained']),
                max_marks=float(row['max_marks']),
                attendance_percentage=float(row['attendance_percentage']),
            ).exists()
            if duplicate_mark:
                continue
            Mark.objects.create(
                student=student,
                subject=subject,
                exam_name=row.get('exam_name', 'Imported') or 'Imported',
                marks_obtained=float(row['marks_obtained']),
                max_marks=float(row['max_marks']),
                attendance_percentage=float(row['attendance_percentage']),
                source_dataset=dataset,
            )
            rows_imported += 1

    dataset.processed = True
    dataset.rows_imported = rows_imported
    dataset.metadata = {
        'rows_before': rows_before,
        'rows_after_cleaning': rows_imported,
        'duplicate_rows': duplicate_rows,
        'numeric_columns': numeric_columns,
        'categorical_columns': categorical_columns,
        'missing_values': {key: int(value) for key, value in df.isna().sum().items()},
    }
    dataset.save(update_fields=['processed', 'rows_imported', 'metadata'])

    return {
        'rows_before': rows_before,
        'rows_imported': rows_imported,
        'rows_dropped': rows_before - rows_imported,
        'duplicate_rows': duplicate_rows,
    }


@staff_required
def dataset_summary(request, pk):
    dataset = get_object_or_404(Dataset, pk=pk)
    marks = dataset.marks.all()
    df = pd.DataFrame(list(marks.values('marks_obtained', 'max_marks', 'attendance_percentage')))
    stats = {}
    if not df.empty:
        df['percentage'] = (df['marks_obtained'] / df['max_marks']) * 100
        stats = {
            'count': int(df['percentage'].count()),
            'mean_pct': round(df['percentage'].mean(), 2),
            'median_pct': round(df['percentage'].median(), 2),
            'std_pct': round(df['percentage'].std(), 2) if len(df) > 1 else 0,
            'min_pct': round(df['percentage'].min(), 2),
            'max_pct': round(df['percentage'].max(), 2),
            'mean_attendance': round(df['attendance_percentage'].mean(), 2),
        }
    return render(request, 'core/dataset_summary.html', {'dataset': dataset, 'stats': stats})


# ---------------------------------------------------------------------------
# Visualization dashboard
# ---------------------------------------------------------------------------

@staff_required
def visualization_dashboard(request):
    marks_qs = Mark.objects.select_related('student', 'subject').all()
    df = pd.DataFrame(list(marks_qs.values(
        'student__class_name', 'subject__name', 'marks_obtained', 'max_marks', 'attendance_percentage'
    )))

    chart_data = {
        'grade_distribution': {'labels': [], 'values': []},
        'subject_performance': {'labels': [], 'values': []},
        'attendance_vs_marks': {'attendance': [], 'marks': []},
        'pass_fail': {'labels': ['Pass', 'Fail'], 'values': [0, 0]},
        'average_marks_by_class': {'labels': [], 'values': []},
    }

    if not df.empty:
        df['percentage'] = (df['marks_obtained'] / df['max_marks']) * 100

        # Grade distribution (A/B/C/D/F bands)
        bins = [0, 40, 50, 60, 75, 100.01]
        labels = ['F (0-39)', 'D (40-49)', 'C (50-59)', 'B (60-74)', 'A (75-100)']
        df['grade'] = pd.cut(df['percentage'], bins=bins, labels=labels, right=False)
        grade_counts = df['grade'].value_counts().reindex(labels, fill_value=0)
        chart_data['grade_distribution'] = {
            'labels': labels,
            'values': [int(v) for v in grade_counts.values],
        }

        # Subject-wise average performance
        subj_avg = df.groupby('subject__name')['percentage'].mean().round(2)
        chart_data['subject_performance'] = {
            'labels': list(subj_avg.index),
            'values': [float(v) for v in subj_avg.values],
        }

        # Attendance vs marks (scatter)
        chart_data['attendance_vs_marks'] = {
            'attendance': [float(v) for v in df['attendance_percentage'].fillna(0)],
            'marks': [float(v) for v in df['percentage']],
        }

        # Pass/fail ratio
        pass_count = int((df['percentage'] >= PASS_MARK).sum())
        fail_count = int((df['percentage'] < PASS_MARK).sum())
        chart_data['pass_fail'] = {'labels': ['Pass', 'Fail'], 'values': [pass_count, fail_count]}

        # Average marks by class
        if 'student__class_name' in df.columns:
            class_avg = df.groupby('student__class_name')['percentage'].mean().round(2)
            chart_data['average_marks_by_class'] = {
                'labels': [c or 'Unassigned' for c in class_avg.index],
                'values': [float(v) for v in class_avg.values],
            }

    return render(request, 'core/visualization_dashboard.html', {
        'chart_data_json': json.dumps(chart_data),
        'has_data': not df.empty,
    })


# ---------------------------------------------------------------------------
# Machine learning: train and predict
# ---------------------------------------------------------------------------

@staff_required
def train_model(request):
    result = None
    if request.method == 'POST':
        try:
            result = ml_utils.train_models(pass_mark=PASS_MARK)
        except (ValueError, TypeError) as exc:
            logger.exception('Model training failed')
            result = {'error': f'Model training could not be completed: {exc}'}
        if 'error' not in result:
            MLModelRun.objects.filter(is_active=True).update(is_active=False)
            MLModelRun.objects.create(
                trained_by=request.user,
                classifier_accuracy=result.get('accuracy'),
                regressor_r2_score=result.get('r2_score'),
                training_samples=result.get('training_samples', 0),
                classifier_path=result.get('classifier_path', ''),
                regressor_path=result.get('regressor_path', ''),
                is_active=True,
                version=MLModelRun.objects.count() + 1,
                features=result.get('features', []),
                target=result.get('target', ''),
                metrics=result,
            )
            AuditLog.objects.create(user=request.user, action='model_trained', object_type='MLModelRun', metadata=result)
            messages.success(request, 'Model trained successfully.')
        else:
            messages.error(request, result['error'])
    latest_model = MLModelRun.objects.filter(is_active=True).first()
    return render(request, 'core/train_model.html', {'result': result, 'latest_model': latest_model})


@staff_required
def predict_result(request):
    prediction = None
    if request.method == 'POST':
        form = PredictionInputForm(request.POST)
        if form.is_valid():
            student = form.cleaned_data['student']
            attendance = form.cleaned_data['attendance_percentage']
            prev_marks = form.cleaned_data['previous_marks_percentage']
            try:
                result, probability, predicted_marks = ml_utils.predict_for_student(attendance, prev_marks)
                model_run = MLModelRun.objects.filter(is_active=True).first()
                prediction = PredictionResult.objects.create(
                    student=student,
                    model_run=model_run,
                    input_attendance=attendance,
                    input_previous_marks=prev_marks,
                    predicted_result=result,
                    predicted_probability=probability,
                    predicted_marks=predicted_marks,
                    risk_level=student.risk_level(PASS_MARK, getattr(settings, 'ATTENDANCE_WARNING_PERCENTAGE', 75)),
                    input_features={'avg_attendance': attendance, 'avg_marks_pct': prev_marks},
                    model_version=model_run.version if model_run else None,
                )
                AuditLog.objects.create(user=request.user, action='prediction_created', object_type='PredictionResult', object_id=prediction.pk)
            except FileNotFoundError as exc:
                messages.error(request, str(exc))
    else:
        form = PredictionInputForm()
    return render(request, 'core/predict.html', {'form': form, 'prediction': prediction})


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@role_required(CustomUser.ROLE_ADMIN, CustomUser.ROLE_TEACHER, CustomUser.ROLE_STUDENT)
def report_student(request, pk):
    if request.user.role == CustomUser.ROLE_STUDENT:
        own_student = getattr(request.user, 'student_profile', None)
        if own_student is None or own_student.pk != pk:
            messages.error(request, 'You can only view your own report.')
            return redirect('dashboard_student')
    student = get_object_or_404(Student, pk=pk)
    marks = student.marks.select_related('subject').all()
    return render(request, 'core/report_student.html', {
        'student': student,
        'marks': marks,
        'average': student.average_marks_percentage(),
        'attendance': student.average_attendance(),
        'result': student.overall_result(PASS_MARK),
        'predictions': student.predictions.all(),
    })


@staff_required
def report_class(request):
    class_name = request.GET.get('class_name', '')
    students = Student.objects.all()
    if class_name:
        students = students.filter(class_name=class_name)
    rows = []
    for s in students:
        rows.append({
            'student': s,
            'average': s.average_marks_percentage(),
            'attendance': s.average_attendance(),
            'result': s.overall_result(PASS_MARK),
        })
    class_names = Student.objects.exclude(class_name='').values_list('class_name', flat=True).distinct()
    return render(request, 'core/report_class.html', {
        'rows': rows,
        'class_names': class_names,
        'selected_class': class_name,
    })


@staff_required
def report_predictions(request):
    predictions = PredictionResult.objects.select_related('student', 'model_run').all()
    return render(request, 'core/report_predictions.html', {'predictions': predictions})

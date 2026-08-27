from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import AuditLog, CustomUser, Dataset, GradeScale, Mark, MLModelRun, PredictionResult, Student, Subject


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('Role', {'fields': ('role',)}),)
    list_display = ('username', 'email', 'role', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_superuser')


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('roll_no', 'full_name', 'class_name', 'section', 'status', 'email')
    search_fields = ('roll_no', 'full_name', 'class_name', 'section', 'email')
    list_filter = ('class_name', 'section', 'status')


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('name',)


@admin.register(Mark)
class MarkAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'exam_name', 'marks_obtained', 'max_marks', 'attendance_percentage', 'teacher')
    list_filter = ('subject', 'exam_name')
    search_fields = ('student__roll_no', 'student__full_name')


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ('id', 'uploaded_by', 'uploaded_at', 'processed', 'rows_imported')


@admin.register(MLModelRun)
class MLModelRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'version', 'problem_type', 'trained_at', 'classifier_accuracy', 'regressor_r2_score', 'is_active')
    list_filter = ('problem_type', 'is_active')


@admin.register(PredictionResult)
class PredictionResultAdmin(admin.ModelAdmin):
    list_display = ('student', 'predicted_result', 'predicted_probability', 'predicted_marks', 'created_at')
    list_filter = ('predicted_result',)


@admin.register(GradeScale)
class GradeScaleAdmin(admin.ModelAdmin):
    list_display = ('grade', 'minimum_percentage', 'description')
    ordering = ('-minimum_percentage',)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('action', 'user', 'object_type', 'object_id', 'created_at')
    list_filter = ('action', 'object_type')
    search_fields = ('action', 'object_type', 'object_id', 'user__username')
    readonly_fields = ('user', 'action', 'object_type', 'object_id', 'metadata', 'created_at')

from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.DevcastleLoginView.as_view(), name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('redirect/', views.post_login_redirect, name='post_login_redirect'),

    path('dashboard/admin/', views.dashboard_admin, name='dashboard_admin'),
    path('dashboard/teacher/', views.dashboard_teacher, name='dashboard_teacher'),
    path('dashboard/student/', views.dashboard_student, name='dashboard_student'),
    path('chatbot/', views.chatbot, name='chatbot'),

    path('students/', views.student_list, name='student_list'),
    path('students/add/', views.student_create, name='student_create'),
    path('students/<int:pk>/edit/', views.student_edit, name='student_edit'),
    path('students/<int:pk>/delete/', views.student_delete, name='student_delete'),
    path('students/<int:pk>/', views.student_detail, name='student_detail'),

    path('marks/add/', views.mark_create, name='mark_create'),
    path('subjects/', views.subject_list, name='subject_list'),
    path('subjects/add/', views.subject_create, name='subject_create'),

    path('datasets/upload/', views.dataset_upload, name='dataset_upload'),
    path('datasets/<int:pk>/summary/', views.dataset_summary, name='dataset_summary'),

    path('dashboard/charts/', views.visualization_dashboard, name='visualization_dashboard'),

    path('ml/train/', views.train_model, name='train_model'),
    path('ml/predict/', views.predict_result, name='predict_result'),

    path('reports/student/<int:pk>/', views.report_student, name='report_student'),
    path('reports/class/', views.report_class, name='report_class'),
    path('reports/predictions/', views.report_predictions, name='report_predictions'),
]

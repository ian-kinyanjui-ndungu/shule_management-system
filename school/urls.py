from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'school'

urlpatterns = [
    # Authentication URLs
    path('', views.login_view, name='login'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    
    # Password Recovery URLs
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='school/password_reset.html',
        email_template_name='school/password_reset_email.html',
        success_url='/school/password-reset/done/',
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='school/password_reset_done.html'
    ), name='password_reset_done'),
    path('password-reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='school/password_reset_confirm.html',
        success_url='/school/password-reset-complete/',
    ), name='password_reset_confirm'),
    path('password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='school/password_reset_complete.html'
    ), name='password_reset_complete'),

    # Dashboard URLs
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('teacher-dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('student-dashboard/', views.student_dashboard, name='student_dashboard'),

    # Student Management URLs
    path('students/', views.student_list, name='student_list'),
    path('students/create/', views.student_create, name='student_create'),

    # Teacher Management URLs
    path('teachers/', views.teacher_list, name='teacher_list'),

    # Marks Management URLs
    path('marks/entry/', views.mark_entry, name='mark_entry'),
    path('marks/view/', views.view_marks, name='view_marks'),
    path('marks/export/', views.export_marks_csv, name='export_marks'),

    # Payment URLs
    path('payments/', views.payment_page, name='payment_page'),
    path('payments/status/<int:payment_id>/', views.payment_status, name='payment_status'),
    path('payments/callback/', views.daraja_callback, name='daraja_callback'),

    # Classroom Management URLs
    path('classrooms/', views.classroom_list, name='classroom_list'),
    path('classrooms/create/', views.classroom_create, name='classroom_create'),

    # Subject Management URLs
    path('subjects/', views.subject_list, name='subject_list'),
    path('subjects/create/', views.subject_create, name='subject_create'),

    # API Endpoints
    path('api/students/<int:student_id>/marks/', views.api_student_marks, name='api_student_marks'),
    path('api/marks/', views.api_create_mark, name='api_create_mark'),
    path('api/payments/stk/', views.api_initiate_payment, name='api_initiate_payment'),
]
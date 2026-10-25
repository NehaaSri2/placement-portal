from django.urls import path
from . import views

urlpatterns = [
    # Index
    path('', views.index, name='index'),

    # Auth
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('register/', views.user_register, name='register'),
    path('change-password/', views.change_password, name='change_password'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Company CRUD
    path('companies/', views.company_list, name='company_list'),
    path('companies/add/', views.company_add, name='company_add'),
    path('companies/edit/<int:pk>/', views.company_edit, name='company_edit'),
    path('companies/delete/<int:pk>/', views.company_delete, name='company_delete'),

    # Job Drive CRUD
    path('drives/', views.drive_list, name='drive_list'),
    path('drives/add/', views.drive_add, name='drive_add'),
    path('drives/edit/<int:pk>/', views.drive_edit, name='drive_edit'),
    path('drives/delete/<int:pk>/', views.drive_delete, name='drive_delete'),

    # Student CRUD
    path('students/', views.student_list, name='student_list'),
    path('students/add/', views.student_add, name='student_add'),
    path('students/edit/<int:pk>/', views.student_edit, name='student_edit'),
    path('students/delete/<int:pk>/', views.student_delete, name='student_delete'),

    # Application CRUD  
    path('applications/', views.application_list, name='application_list'),
    path('applications/add/', views.application_add, name='application_add'),
    path('applications/edit/<int:pk>/', views.application_edit, name='application_edit'),
    path('applications/delete/<int:pk>/', views.application_delete, name='application_delete'),

    # File Upload
    path('students/<int:pk>/upload-resume/', views.upload_resume, name='upload_resume'),
    path('students/<int:pk>/upload-photo/', views.upload_photo, name='upload_photo'),
    path('students/<int:pk>/detail/', views.student_detail, name='student_detail'),

    # User Profile 
    path('profile/', views.profile, name='profile'),
    path('profile/edit/', views.profile_edit, name='profile_edit'),

    # Reports 
    path('reports/', views.reports, name='reports'),

    # Excel Export 
    path('students/export-excel/', views.export_students_excel, name='export_students_excel'),
    path('applications/export-excel/', views.export_applications_excel, name='export_applications_excel'),

    # PDF Export
    path('students/export-pdf/', views.export_students_pdf, name='export_students_pdf'),
    path('students/<int:pk>/certificate/', views.generate_certificate, name='generate_certificate'),
    path('reports/export-pdf/', views.export_reports_pdf, name='export_reports_pdf'),

    # Notifications 
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/mark-read/<int:pk>/', views.mark_notification_read, name='mark_notification_read'),
    path('notifications/mark-all-read/', views.mark_all_read, name='mark_all_read'),
    path('notifications/send/', views.send_notification, name='send_notification'),

    # AI Resume Screening 
path('applications/<int:pk>/screen-resume/', views.screen_resume, name='screen_resume'),
path('applications/rankings/<int:drive_pk>/', views.ai_rankings, name='ai_rankings'),
]
import json
from .decorators import admin_required, staff_required
from django.core.paginator import Paginator
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Student, Company, JobDrive, Application, Branch
from django.db.models import Count, Avg, Q
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from django.http import HttpResponse
from xhtml2pdf import pisa
from django.template.loader import get_template
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .models import Student, Company, JobDrive, Application, Branch, Notification
from .ai_screening import extract_text_from_pdf, screen_resume_with_ai

# ─────────────────────────────────────────
# Index
# ─────────────────────────────────────────
def index(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


# ─────────────────────────────────────────
# Auth
# ─────────────────────────────────────────
def user_login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'placement/login.html')


def user_logout(request):
    logout(request)
    messages.success(request, 'Logged out successfully.')
    return redirect('login')


def user_register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password1 = request.POST['password1']
        password2 = request.POST['password2']
        if password1 != password2:
            messages.error(request, 'Passwords do not match.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
        elif User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password1
            )
            user.save()
            messages.success(request, 'Account created! Please login.')
            return redirect('login')
    return render(request, 'placement/register.html')


@login_required
def change_password(request):
    if request.method == 'POST':
        current = request.POST['current_password']
        new1 = request.POST['new_password1']
        new2 = request.POST['new_password2']
        user = authenticate(
            request,
            username=request.user.username,
            password=current
        )
        if user is None:
            messages.error(request, 'Current password is incorrect.')
        elif new1 != new2:
            messages.error(request, 'New passwords do not match.')
        elif len(new1) < 8:
            messages.error(request, 'Password must be at least 8 characters.')
        else:
            user.set_password(new1)
            user.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password changed successfully!')
            return redirect('dashboard')
    return render(request, 'placement/change_password.html')


# ─────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────
@login_required
def dashboard(request):
    total_students = Student.objects.count()
    total_companies = Company.objects.count()
    active_drives = JobDrive.objects.filter(status='ongoing').count()
    placed_students = Student.objects.filter(is_placed=True).count()
    not_placed_students = total_students - placed_students
    upcoming_drives = JobDrive.objects.filter(
        status='upcoming'
    ).order_by('drive_date')[:5]
    recent_applications = Application.objects.order_by('-applied_at')[:5]

    # Chart Data: Branch wise placement
    branch_data = Branch.objects.annotate(
        placed=Count('student', filter=Q(student__is_placed=True))
    )
    branch_labels = [b.name for b in branch_data]
    branch_values = [b.placed for b in branch_data]

    context = {
        'total_students': total_students,
        'total_companies': total_companies,
        'active_drives': active_drives,
        'placed_students': placed_students,
        'not_placed_students': not_placed_students,
        'upcoming_drives': upcoming_drives,
        'recent_applications': recent_applications,
        'branch_labels': branch_labels,
        'branch_values': branch_values,
    }
    return render(request, 'placement/dashboard.html', context)


# ─────────────────────────────────────────
# Company CRUD
# ─────────────────────────────────────────
@login_required
def company_list(request):
    query = request.GET.get('q', '')
    domain_filter = request.GET.get('domain', '')

    companies = Company.objects.all().order_by('-created_at')

    if query:
        companies = companies.filter(
            name__icontains=query
        ) | companies.filter(
            domain__icontains=query
        ) | companies.filter(
            hr_name__icontains=query
        )

    if domain_filter:
        companies = companies.filter(
            domain__icontains=domain_filter
        )

    # Pagination
    paginator = Paginator(companies, 5)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    all_domains = Company.objects.values_list(
        'domain', flat=True
    ).distinct()

    return render(request, 'placement/company_list.html', {
        'companies': page_obj,
        'page_obj': page_obj,
        'query': query,
        'domain_filter': domain_filter,
        'all_domains': all_domains,
        'total_count': paginator.count,
    })


@admin_required
def company_add(request):
    if request.method == 'POST':
        name = request.POST['name']
        domain = request.POST['domain']
        hr_name = request.POST['hr_name']
        hr_email = request.POST['hr_email']
        hr_phone = request.POST.get('hr_phone', '')
        website = request.POST.get('website', '')
        logo = request.FILES.get('logo')
        if Company.objects.filter(name=name).exists():
            messages.error(request, 'Company already exists.')
        else:
            Company.objects.create(
                name=name,
                domain=domain,
                hr_name=hr_name,
                hr_email=hr_email,
                hr_phone=hr_phone,
                website=website,
                logo=logo
            )
            messages.success(request, f'{name} added successfully!')
            return redirect('company_list')
    return render(request, 'placement/company_form.html',
                  {'action': 'Add'})


@admin_required
def company_edit(request, pk):
    company = get_object_or_404(Company, pk=pk)
    if request.method == 'POST':
        company.name = request.POST['name']
        company.domain = request.POST['domain']
        company.hr_name = request.POST['hr_name']
        company.hr_email = request.POST['hr_email']
        company.hr_phone = request.POST.get('hr_phone', '')
        company.website = request.POST.get('website', '')
        if request.FILES.get('logo'):
            company.logo = request.FILES['logo']
        company.save()
        messages.success(request, f'{company.name} updated successfully!')
        return redirect('company_list')
    return render(request, 'placement/company_form.html',
                  {'action': 'Edit', 'company': company})


@admin_required
def company_delete(request, pk):
    company = get_object_or_404(Company, pk=pk)
    if request.method == 'POST':
        name = company.name
        company.delete()
        messages.success(request, f'{name} deleted successfully!')
        return redirect('company_list')
    return render(request, 'placement/confirm_delete.html',
                  {'object': company, 'type': 'Company'})


# ─────────────────────────────────────────
# Job Drive CRUD
# ─────────────────────────────────────────
@login_required
def drive_list(request):
    query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    company_filter = request.GET.get('company', '')
    package_filter = request.GET.get('package', '')

    drives = JobDrive.objects.all().order_by('-created_at')

    if query:
        drives = drives.filter(
            company__name__icontains=query
        ) | drives.filter(
            title__icontains=query
        ) | drives.filter(
            status__icontains=query
        )

    if status_filter:
        drives = drives.filter(status=status_filter)
    if company_filter:
        drives = drives.filter(company__id=company_filter)
    if package_filter:
        drives = drives.filter(package__gte=package_filter)

    # Pagination
    paginator = Paginator(drives, 5)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    companies = Company.objects.all()
    return render(request, 'placement/drive_list.html', {
        'drives': page_obj,
        'page_obj': page_obj,
        'query': query,
        'companies': companies,
        'status_filter': status_filter,
        'company_filter': company_filter,
        'package_filter': package_filter,
        'total_count': paginator.count,
    })


@admin_required
def drive_add(request):
    companies = Company.objects.all()
    branches = Branch.objects.all()
    if request.method == 'POST':
        company_id = request.POST['company']
        title = request.POST['title']
        description = request.POST.get('description', '')
        package = request.POST['package']
        eligibility_cgpa = request.POST['eligibility_cgpa']
        drive_date = request.POST['drive_date']
        last_date = request.POST['last_date_to_apply']
        status = request.POST['status']
        branch_ids = request.POST.getlist('eligible_branches')
        company = get_object_or_404(Company, pk=company_id)
        drive = JobDrive.objects.create(
            company=company,
            title=title,
            description=description,
            package=package,
            eligibility_cgpa=eligibility_cgpa,
            drive_date=drive_date,
            last_date_to_apply=last_date,
            status=status
        )
        drive.eligible_branches.set(branch_ids)
        drive.save()
        messages.success(request, f'Drive for {company.name} added!')
        return redirect('drive_list')
    return render(request, 'placement/drive_form.html', {
        'action': 'Add',
        'companies': companies,
        'branches': branches
    })


@admin_required
def drive_edit(request, pk):
    drive = get_object_or_404(JobDrive, pk=pk)
    companies = Company.objects.all()
    branches = Branch.objects.all()
    if request.method == 'POST':
        drive.company = get_object_or_404(
            Company, pk=request.POST['company']
        )
        drive.title = request.POST['title']
        drive.description = request.POST.get('description', '')
        drive.package = request.POST['package']
        drive.eligibility_cgpa = request.POST['eligibility_cgpa']
        drive.drive_date = request.POST['drive_date']
        drive.last_date_to_apply = request.POST['last_date_to_apply']
        drive.status = request.POST['status']
        drive.eligible_branches.set(request.POST.getlist('eligible_branches'))
        drive.save()
        messages.success(request, 'Drive updated successfully!')
        return redirect('drive_list')
    return render(request, 'placement/drive_form.html', {
        'action': 'Edit',
        'drive': drive,
        'companies': companies,
        'branches': branches
    })


@admin_required
def drive_delete(request, pk):
    drive = get_object_or_404(JobDrive, pk=pk)
    if request.method == 'POST':
        drive.delete()
        messages.success(request, 'Drive deleted successfully!')
        return redirect('drive_list')
    return render(request, 'placement/confirm_delete.html',
                  {'object': drive, 'type': 'Job Drive'})


# ─────────────────────────────────────────
# Student CRUD
# ─────────────────────────────────────────
@login_required
def student_list(request):
    query = request.GET.get('q', '')
    branch_filter = request.GET.get('branch', '')
    year_filter = request.GET.get('year', '')
    placed_filter = request.GET.get('placed', '')

    students = Student.objects.all().order_by('-created_at')

    if query:
        students = students.filter(
            user__first_name__icontains=query
        ) | students.filter(
            user__last_name__icontains=query
        ) | students.filter(
            roll_number__icontains=query
        ) | students.filter(
            branch__name__icontains=query
        )

    if branch_filter:
        students = students.filter(branch__id=branch_filter)
    if year_filter:
        students = students.filter(year=year_filter)
    if placed_filter != '':
        if placed_filter == '1':
            students = students.filter(is_placed=True)
        elif placed_filter == '0':
            students = students.filter(is_placed=False)

    # Pagination
    paginator = Paginator(students, 5)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    branches = Branch.objects.all()
    return render(request, 'placement/student_list.html', {
        'students': page_obj,
        'page_obj': page_obj,
        'query': query,
        'branches': branches,
        'branch_filter': branch_filter,
        'year_filter': year_filter,
        'placed_filter': placed_filter,
        'total_count': paginator.count,
    })


@admin_required
def student_add(request):
    branches = Branch.objects.all()
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password = request.POST['password']
        first_name = request.POST['first_name']
        last_name = request.POST['last_name']
        roll_number = request.POST['roll_number']
        branch_id = request.POST['branch']
        year = request.POST['year']
        cgpa = request.POST['cgpa']
        phone = request.POST.get('phone', '')
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
        elif Student.objects.filter(roll_number=roll_number).exists():
            messages.error(request, 'Roll number already exists.')
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name
            )
            branch = get_object_or_404(Branch, pk=branch_id)
            Student.objects.create(
                user=user,
                roll_number=roll_number,
                branch=branch,
                year=year,
                cgpa=cgpa,
                phone=phone
            )
            messages.success(request, f'Student {first_name} added!')
            return redirect('student_list')
    return render(request, 'placement/student_form.html', {
        'action': 'Add',
        'branches': branches
    })


@admin_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    branches = Branch.objects.all()
    if request.method == 'POST':
        student.user.first_name = request.POST['first_name']
        student.user.last_name = request.POST['last_name']
        student.user.email = request.POST['email']
        student.user.save()
        student.roll_number = request.POST['roll_number']
        student.branch = get_object_or_404(
            Branch, pk=request.POST['branch']
        )
        student.year = request.POST['year']
        student.cgpa = request.POST['cgpa']
        student.phone = request.POST.get('phone', '')
        student.is_placed = 'is_placed' in request.POST
        student.save()
        messages.success(request, 'Student updated successfully!')
        return redirect('student_list')
    return render(request, 'placement/student_form.html', {
        'action': 'Edit',
        'student': student,
        'branches': branches
    })


@admin_required
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        student.user.delete()
        messages.success(request, 'Student deleted successfully!')
        return redirect('student_list')
    return render(request, 'placement/confirm_delete.html',
                  {'object': student, 'type': 'Student'})
    # ─────────────────────────────────────────
# Application CRUD
# ─────────────────────────────────────────
@login_required
def application_list(request):
    query = request.GET.get('q', '')
    status_filter = request.GET.get('status', '')
    drive_filter = request.GET.get('drive', '')

    applications = Application.objects.all().order_by('-applied_at')

    if query:
        applications = applications.filter(
            student__user__first_name__icontains=query
        ) | applications.filter(
            student__user__last_name__icontains=query
        ) | applications.filter(
            student__roll_number__icontains=query
        ) | applications.filter(
            job_drive__company__name__icontains=query
        )

    if status_filter:
        applications = applications.filter(status=status_filter)
    if drive_filter:
        applications = applications.filter(job_drive__id=drive_filter)

    # Pagination
    paginator = Paginator(applications, 5)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    drives = JobDrive.objects.all()
    return render(request, 'placement/application_list.html', {
        'applications': page_obj,
        'page_obj': page_obj,
        'query': query,
        'status_filter': status_filter,
        'drive_filter': drive_filter,
        'drives': drives,
        'total_count': paginator.count,
    })


@admin_required
def application_add(request):
    students = Student.objects.all()
    drives = JobDrive.objects.all()
    if request.method == 'POST':
        student_id = request.POST['student']
        drive_id = request.POST['job_drive']
        status = request.POST['status']
        student = get_object_or_404(Student, pk=student_id)
        drive = get_object_or_404(JobDrive, pk=drive_id)

        # Check duplicate
        if Application.objects.filter(
            student=student, job_drive=drive
        ).exists():
            messages.error(request,
                'This student already applied for this drive.')
        else:
            Application.objects.create(
                student=student,
                job_drive=drive,
                status=status
            )
            messages.success(request,
                f'Application added for {student}!')
            return redirect('application_list')
    return render(request, 'placement/application_form.html', {
        'action': 'Add',
        'students': students,
        'drives': drives,
    })


@staff_required
def application_edit(request, pk):
    application = get_object_or_404(Application, pk=pk)
    students = Student.objects.all()
    drives = JobDrive.objects.all()

    if request.method == 'POST':
        application.student = get_object_or_404(
            Student, pk=request.POST['student']
        )
        application.job_drive = get_object_or_404(
            JobDrive, pk=request.POST['job_drive']
        )

        old_status = application.status
        application.status = request.POST['status']

        # Auto update placed status
        if application.status == 'selected':
            application.student.is_placed = True
            application.student.save()

        application.save()

        # Send notification if status changed
        if old_status != application.status:
            status_messages = {
                'shortlisted': (
                    f'Congratulations! You have been shortlisted for '
                    f'{application.job_drive.company.name} — '
                    f'{application.job_drive.title}',
                    'success'
                ),
                'selected': (
                    f'Congratulations! You have been SELECTED at '
                    f'{application.job_drive.company.name} as '
                    f'{application.job_drive.title} with '
                    f'{application.job_drive.package} LPA!',
                    'success'
                ),
                'rejected': (
                    f'Your application for '
                    f'{application.job_drive.company.name} — '
                    f'{application.job_drive.title} was not selected. '
                    f'Keep trying!',
                    'warning'
                ),
                'applied': (
                    f'Your application status has been updated for '
                    f'{application.job_drive.company.name}.',
                    'info'
                ),
            }
            if application.status in status_messages:
                msg, ntype = status_messages[application.status]
                create_notification(
                    application.student.user,
                    f'Application Update — '
                    f'{application.job_drive.company.name}',
                    msg,
                    ntype
                )

        messages.success(request, 'Application updated!')
        return redirect('application_list')

    return render(request, 'placement/application_form.html', {
        'action': 'Edit',
        'application': application,
        'students': students,
        'drives': drives,
    })


@admin_required
def application_delete(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if request.method == 'POST':
        application.delete()
        messages.success(request, 'Application deleted!')
        return redirect('application_list')
    return render(request, 'placement/confirm_delete.html', {
        'object': application,
        'type': 'Application'
    })
# ─────────────────────────────────────────
# Student Detail
# ─────────────────────────────────────────
@login_required
def student_detail(request, pk):
    student = get_object_or_404(Student, pk=pk)
    applications = Application.objects.filter(
        student=student
    ).order_by('-applied_at')
    return render(request, 'placement/student_detail.html', {
        'student': student,
        'applications': applications,
    })


# ─────────────────────────────────────────
# Upload Resume
# ─────────────────────────────────────────
@login_required
def upload_resume(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        resume = request.FILES.get('resume')
        if not resume:
            messages.error(request, 'Please select a file.')
        elif not resume.name.endswith('.pdf'):
            messages.error(request, 'Only PDF files are allowed.')
        elif resume.size > 5 * 1024 * 1024:
            messages.error(request, 'File size must be under 5MB.')
        else:
            student.resume = resume
            student.save()
            messages.success(request,
                'Resume uploaded successfully!')
            return redirect('student_detail', pk=pk)
    return render(request, 'placement/upload_resume.html', {
        'student': student
    })


# ─────────────────────────────────────────
# Upload Photo
# ─────────────────────────────────────────
@login_required
def upload_photo(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        photo = request.FILES.get('photo')
        if not photo:
            messages.error(request, 'Please select a photo.')
        elif not photo.name.lower().endswith(
            ('.jpg', '.jpeg', '.png')
        ):
            messages.error(request,
                'Only JPG and PNG files are allowed.')
        elif photo.size > 2 * 1024 * 1024:
            messages.error(request,
                'Photo size must be under 2MB.')
        else:
            student.photo = photo
            student.save()
            messages.success(request,
                'Photo uploaded successfully!')
            return redirect('student_detail', pk=pk)
    return render(request, 'placement/upload_photo.html', {
        'student': student
    })

# ─────────────────────────────────────────
# User Profile
# ─────────────────────────────────────────
@login_required
def profile(request):
    # Check if logged in user is a student
    try:
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        student = None

    return render(request, 'placement/profile.html', {
        'student': student
    })


@login_required
def profile_edit(request):
    if request.method == 'POST':
        # Update User model
        request.user.first_name = request.POST.get('first_name', '')
        request.user.last_name = request.POST.get('last_name', '')
        request.user.email = request.POST.get('email', '')
        request.user.save()

        # Update Student model if exists
        try:
            student = Student.objects.get(user=request.user)
            student.phone = request.POST.get('phone', '')
            student.cgpa = request.POST.get('cgpa', student.cgpa)
            student.save()
        except Student.DoesNotExist:
            pass

        messages.success(request, 'Profile updated successfully!')
        return redirect('profile')

    try:
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        student = None

    return render(request, 'placement/profile_edit.html', {
        'student': student
    })
# ─────────────────────────────────────────
# Reports
# ─────────────────────────────────────────
@admin_required
def reports(request):
    total_students = Student.objects.count()
    total_placed = Student.objects.filter(is_placed=True).count()
    total_not_placed = total_students - total_placed
    placement_percentage = round(
        (total_placed / total_students * 100), 1
    ) if total_students > 0 else 0

    branch_report = Branch.objects.annotate(
        total=Count('student'),
        placed=Count('student', filter=Q(student__is_placed=True))
    )

    company_report = Company.objects.annotate(
        total_drives=Count('jobdrive', distinct=True),
        total_applications=Count('jobdrive__application', distinct=True),
        total_selected=Count(
            'jobdrive__application',
            filter=Q(jobdrive__application__status='selected'),
            distinct=True
        )
    )

    year_report = []
    for year in [1, 2, 3, 4]:
        year_students = Student.objects.filter(year=year)
        year_total = year_students.count()
        year_placed = year_students.filter(is_placed=True).count()
        year_percentage = round(
            (year_placed / year_total * 100), 1
        ) if year_total > 0 else 0
        year_report.append({
            'year': year,
            'total': year_total,
            'placed': year_placed,
            'percentage': year_percentage,
        })

    status_report = Application.objects.values('status').annotate(
        count=Count('id')
    )

    avg_package = JobDrive.objects.aggregate(
        avg=Avg('package')
    )['avg'] or 0

    # Chart Data
    status_labels = [s['status'].capitalize() for s in status_report]
    status_values = [s['count'] for s in status_report]

    branch_chart_labels = [b.name for b in branch_report]
    branch_chart_placed = [b.placed for b in branch_report]
    branch_chart_total = [b.total for b in branch_report]

    context = {
        'total_students': total_students,
        'total_placed': total_placed,
        'total_not_placed': total_not_placed,
        'placement_percentage': placement_percentage,
        'branch_report': branch_report,
        'company_report': company_report,
        'year_report': year_report,
        'status_report': status_report,
        'avg_package': round(avg_package, 2),
        'status_labels': json.dumps(status_labels),
        'status_values': json.dumps(status_values),
        'branch_chart_labels': json.dumps(branch_chart_labels),
        'branch_chart_placed': json.dumps(branch_chart_placed),
        'branch_chart_total': json.dumps(branch_chart_total),
    }
    return render(request, 'placement/reports.html', context)

# ─────────────────────────────────────────
# Excel Export — Students
# ─────────────────────────────────────────
@admin_required
def export_students_excel(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Students"

    # Header styling
    header_fill = PatternFill(
        start_color="1E3A5F", end_color="1E3A5F", fill_type="solid"
    )
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_alignment = Alignment(horizontal="center", vertical="center")

    # Headers
    headers = [
        'S.No', 'Name', 'Roll Number', 'Branch', 'Year',
        'CGPA', 'Phone', 'Email', 'Status'
    ]
    ws.append(headers)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

    # Data rows
    students = Student.objects.all().select_related('user', 'branch')
    for i, student in enumerate(students, start=1):
        ws.append([
            i,
            student.user.get_full_name() or student.user.username,
            student.roll_number,
            student.branch.name if student.branch else '',
            student.year,
            student.cgpa,
            student.phone,
            student.user.email,
            'Placed' if student.is_placed else 'Not Placed',
        ])

    # Column widths
    column_widths = [6, 25, 15, 20, 8, 8, 15, 28, 14]
    for i, width in enumerate(column_widths, start=1):
        ws.column_dimensions[
            openpyxl.utils.get_column_letter(i)
        ].width = width

    # Response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="students_report.xlsx"'
    wb.save(response)
    return response

# ─────────────────────────────────────────
# Excel Export — Applications
# ─────────────────────────────────────────
@staff_required
def export_applications_excel(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Applications"

    header_fill = PatternFill(
        start_color="1E3A5F", end_color="1E3A5F", fill_type="solid"
    )
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_alignment = Alignment(horizontal="center", vertical="center")

    headers = [
        'S.No', 'Student Name', 'Roll Number', 'Company',
        'Role', 'Package (LPA)', 'Applied On', 'AI Score', 'Status'
    ]
    ws.append(headers)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment

    applications = Application.objects.all().select_related(
        'student__user', 'job_drive__company'
    )
    for i, app in enumerate(applications, start=1):
        ws.append([
            i,
            app.student.user.get_full_name() or app.student.user.username,
            app.student.roll_number,
            app.job_drive.company.name,
            app.job_drive.title,
            app.job_drive.package,
            app.applied_at.strftime('%d-%m-%Y'),
            app.ai_score if app.ai_score else 'Not scored',
            app.status.capitalize(),
        ])

    column_widths = [6, 25, 15, 20, 20, 14, 14, 12, 14]
    for i, width in enumerate(column_widths, start=1):
        ws.column_dimensions[
            openpyxl.utils.get_column_letter(i)
        ].width = width

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="applications_report.xlsx"'
    wb.save(response)
    return response

# ─────────────────────────────────────────
# PDF Helper Function
# ─────────────────────────────────────────
def render_to_pdf(template_path, context, filename):
    template = get_template(template_path)
    html = template.render(context)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('PDF generation error', status=500)
    return response


# ─────────────────────────────────────────
# Export Students as PDF
# ─────────────────────────────────────────
@admin_required
def export_students_pdf(request):
    students = Student.objects.all().select_related('user', 'branch')
    context = {
        'students': students,
        'total': students.count(),
        'placed': students.filter(is_placed=True).count(),
    }
    return render_to_pdf(
        'placement/pdf_students.html',
        context,
        'students_report.pdf'
    )


# ─────────────────────────────────────────
# Generate Placement Certificate
# ─────────────────────────────────────────
@login_required
def generate_certificate(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if not student.is_placed:
        messages.error(request,
            'Certificate available only for placed students.')
        return redirect('student_detail', pk=pk)

    selected_app = Application.objects.filter(
        student=student,
        status='selected'
    ).select_related('job_drive__company').first()

    if not selected_app:
        selected_app = Application.objects.filter(
            student=student
        ).select_related('job_drive__company').first()

    if selected_app and selected_app.job_drive:
        company = selected_app.job_drive.company.name
        role = selected_app.job_drive.title
        package = str(selected_app.job_drive.package)
    else:
        company = 'a reputed organization'
        role = 'Professional'
        package = '---'

    import datetime
    current_year = str(datetime.datetime.now().year)
    today_str = datetime.date.today().strftime("%d %b %Y")

    navy      = HexColor('#1E3A5F')
    gold      = HexColor('#C9A84C')
    lightgold = HexColor('#F8F4E8')
    gray      = HexColor('#64748B')
    darktext  = HexColor('#1E293B')
    lightgray = HexColor('#94A3B8')
    white_c   = HexColor('#FFFFFF')

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="certificate_{student.roll_number}.pdf"'
    )

    page_w, page_h = landscape(A4)
    c = canvas.Canvas(response, pagesize=landscape(A4))

    # ── BACKGROUND ──
    c.setFillColor(white_c)
    c.rect(0, 0, page_w, page_h, fill=1, stroke=0)

    # ── OUTER BORDER (Navy) ──
    c.setStrokeColor(navy)
    c.setLineWidth(14)
    c.rect(10*mm, 10*mm,
           page_w - 20*mm, page_h - 20*mm,
           fill=0, stroke=1)

    # ── INNER BORDER (Gold) ──
    c.setStrokeColor(gold)
    c.setLineWidth(3)
    c.rect(14*mm, 14*mm,
           page_w - 28*mm, page_h - 28*mm,
           fill=0, stroke=1)

    # ── TOP NAVY BAND ──
    c.setFillColor(navy)
    c.rect(14*mm, page_h - 32*mm,
           page_w - 28*mm, 18*mm,
           fill=1, stroke=0)
    c.setFillColor(gold)
    c.setFont('Helvetica-Bold', 9)
    c.drawCentredString(
        page_w/2,
        page_h - 32*mm + 6*mm,
        u'\u2605   PlacementHub Campus Recruitment System   \u2605'
    )

    # ── BOTTOM NAVY BAND ──
    c.setFillColor(navy)
    c.rect(14*mm, 14*mm,
           page_w - 28*mm, 16*mm,
           fill=1, stroke=0)

    # ── LOGO BOX (Left) ──
    c.setFillColor(navy)
    c.roundRect(22*mm, page_h - 63*mm,
            24*mm, 24*mm, 4*mm, fill=1, stroke=0)
    c.setStrokeColor(gold)
    c.setLineWidth(2)
    c.roundRect(22*mm, page_h - 63*mm,
            24*mm, 24*mm, 4*mm, fill=0, stroke=1)
    c.setFillColor(gold)
    c.setFont('Helvetica-Bold', 13)
    c.drawCentredString(34*mm, page_h - 53*mm, 'PH')

    # ── YEAR BADGE (Right) ──
    c.setFillColor(lightgold)
    c.roundRect(page_w - 46*mm, page_h - 63*mm,
                24*mm, 24*mm, 4*mm, fill=1, stroke=0)
    c.setStrokeColor(gold)
    c.setLineWidth(2)
    c.roundRect(page_w - 46*mm, page_h - 63*mm,
                24*mm, 24*mm, 4*mm, fill=0, stroke=1)
    c.setFillColor(navy)
    c.setFont('Helvetica-Bold', 12)
    c.drawCentredString(page_w - 34*mm,
        page_h - 53*mm, current_year)

    # ── PORTAL NAME ──
    c.setFillColor(navy)
    c.setFont('Helvetica-Bold', 26)
    c.drawCentredString(
        page_w/2, page_h - 48*mm, 'PLACEMENT HUB'
    )
    c.setFillColor(gray)
    c.setFont('Helvetica', 9)
    c.drawCentredString(
        page_w/2, page_h - 55*mm,
        'C A M P U S   P L A C E M E N T   P O R T A L'
    )

    # ── GOLD DIVIDER (single, below portal name) ──
    def draw_divider(y, width=130*mm):
        xs = page_w/2 - width/2
        c.setStrokeColor(gold)
        c.setLineWidth(1.5)
        c.line(xs, y, xs + width, y)

    draw_divider(page_h - 60*mm)

    # ── CERTIFICATE TITLE ──
    c.setFillColor(navy)
    c.setFont('Times-BoldItalic', 32)
    c.drawCentredString(
        page_w/2, page_h - 74*mm,
        'Certificate of Placement'
    )

    # ── SINGLE DIVIDER below title ──
    draw_divider(page_h - 79*mm, 100*mm)

    # ── PRESENTED TO ──
    c.setFillColor(gray)
    c.setFont('Times-Italic', 12)
    c.drawCentredString(
        page_w/2, page_h - 88*mm,
        'This certificate is proudly presented to'
    )

    # ── STUDENT NAME ──
    student_name = (
        student.user.get_full_name() or student.user.username
    )
    c.setFillColor(navy)
    c.setFont('Times-BoldItalic', 38)
    c.drawCentredString(
        page_w/2, page_h - 103*mm, student_name
    )

    # ── DETAILS ROW ──
    c.setFillColor(navy)
    c.setFont('Helvetica-Bold', 10)
    details = (
        f"Roll Number: {student.roll_number}   |   "
        f"Branch: {student.branch}   |   "
        f"CGPA: {student.cgpa}"
    )
    c.drawCentredString(page_w/2, page_h - 112*mm, details)

    draw_divider(page_h - 117*mm, 100*mm)

    # ── MAIN TEXT ──
    c.setFillColor(darktext)
    c.setFont('Helvetica', 11)
    line1 = (
        f'This is to certify that {student_name} has '
        f'successfully secured placement as a {role}'
    )
    c.drawCentredString(page_w/2, page_h - 126*mm, line1)

    c.setFont('Helvetica-Bold', 11)
    line2 = (
        f'at {company} with an annual package of '
        f'{package} LPA.'
    )
    c.drawCentredString(page_w/2, page_h - 134*mm, line2)

    c.setFont('Helvetica', 11)
    c.setFillColor(gray)
    line3 = (
        'We congratulate the student and wish them '
        'great success in their career.'
    )
    c.drawCentredString(page_w/2, page_h - 142*mm, line3)

    # ── BOTTOM SECTION ──
    # Left side: Certificate ID + Verify
    c.setFillColor(navy)
    c.setFont('Helvetica-Bold', 9)
    c.drawString(
        22*mm, 38*mm,
        f'Certificate ID: PLACE-{student.roll_number}-{current_year}'
    )
    c.setFillColor(lightgray)
    c.setFont('Helvetica', 8)
    c.drawString(
        22*mm, 33*mm,
        f'Verify: placementhub.edu/verify/{student.roll_number}'
    )

    # Center: Issued on + date
    c.setFillColor(navy)
    c.setFont('Helvetica-Bold', 10)
    c.drawCentredString(
        page_w/2, 38*mm,
        f'Issued on: {today_str}'
    )
    c.setFillColor(lightgray)
    c.setFont('Helvetica', 8)
    c.drawCentredString(
        page_w/2, 33*mm,
        'PlacementHub Campus Recruitment System'
    )

    # Right side: Authorised by Placement Office
    c.setFillColor(navy)
    c.setFont('Helvetica-Bold', 9)
    c.drawRightString(
        page_w - 22*mm, 38*mm,
        'Authorised by Placement Office'
    )
    c.setFillColor(lightgray)
    c.setFont('Helvetica', 8)
    c.drawRightString(
        page_w - 22*mm, 33*mm,
        'PlacementHub Portal'
    )

    c.save()
    return response


# ─────────────────────────────────────────
# Export Reports as PDF
# ─────────────────────────────────────────
@admin_required
def export_reports_pdf(request):
    total_students = Student.objects.count()
    total_placed = Student.objects.filter(is_placed=True).count()
    placement_percentage = round(
        (total_placed / total_students * 100), 1
    ) if total_students > 0 else 0

    branch_report = Branch.objects.annotate(
        total=Count('student'),
        placed=Count('student', filter=Q(student__is_placed=True))
    )

    company_report = Company.objects.annotate(
        total_drives=Count('jobdrive', distinct=True),
        total_selected=Count(
            'jobdrive__application',
            filter=Q(jobdrive__application__status='selected'),
            distinct=True
        )
    )

    context = {
        'total_students': total_students,
        'total_placed': total_placed,
        'placement_percentage': placement_percentage,
        'branch_report': branch_report,
        'company_report': company_report,
    }
    return render_to_pdf(
        'placement/pdf_reports.html',
        context,
        'placement_report.pdf'
    )
# ─────────────────────────────────────────
# Notifications
# ─────────────────────────────────────────
@login_required
def notifications(request):
    notifs = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')
    unread_count = notifs.filter(is_read=False).count()
    return render(request, 'placement/notifications.html', {
        'notifs': notifs,
        'unread_count': unread_count,
    })


@login_required
def mark_notification_read(request, pk):
    notif = get_object_or_404(
        Notification, pk=pk, user=request.user
    )
    notif.is_read = True
    notif.save()
    return redirect('notifications')


@login_required
def mark_all_read(request):
    Notification.objects.filter(
        user=request.user, is_read=False
    ).update(is_read=True)
    messages.success(request, 'All notifications marked as read.')
    return redirect('notifications')


@admin_required
def send_notification(request):
    students = Student.objects.all().select_related('user')
    if request.method == 'POST':
        title = request.POST.get('title', '')
        message = request.POST.get('message', '')
        notif_type = request.POST.get('notif_type', 'info')
        target = request.POST.get('target', 'all')

        if not title or not message:
            messages.error(request,
                'Title and message are required.')
        else:
            if target == 'all':
                users = User.objects.all()
            elif target == 'students':
                users = User.objects.filter(
                    student__isnull=False
                )
            else:
                users = User.objects.filter(
                    is_staff=True
                )

            count = 0
            for user in users:
                Notification.objects.create(
                    user=user,
                    title=title,
                    message=message,
                    notif_type=notif_type
                )
                count += 1

            messages.success(request,
                f'Notification sent to {count} users!')
            return redirect('send_notification')

    return render(request, 'placement/send_notification.html', {
        'students': students,
    })


# Helper function to create notification
def create_notification(user, title, message,
                        notif_type='info'):
    Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notif_type=notif_type
    )
# ─────────────────────────────────────────
# AI Resume Screening
# ─────────────────────────────────────────
@staff_required
def screen_resume(request, pk):
    application = get_object_or_404(Application, pk=pk)
    student = application.student
    job_drive = application.job_drive

    if not student.resume:
        messages.error(request,
            'Student has not uploaded a resume yet.')
        return redirect('application_list')

    if request.method == 'POST':
        try:
            # Step 1: Extract text from PDF
            resume_path = student.resume.path
            resume_text = extract_text_from_pdf(resume_path)

            if not resume_text or len(resume_text) < 50:
                messages.error(request,
                    'Could not extract text from resume. '
                    'Please ensure it is a text-based PDF.')
                return redirect('application_list')

            # Step 2: Send to Claude API
            result = screen_resume_with_ai(
                resume_text=resume_text,
                job_title=job_drive.title,
                job_description=job_drive.description,
                required_cgpa=job_drive.eligibility_cgpa,
                company_name=job_drive.company.name
            )

            # Step 3: Save results to application
            application.ai_score = result['score']
            application.ai_feedback = (
                f"MATCHED_SKILLS:{result['matched_skills']}\n"
                f"MISSING_SKILLS:{result['missing_skills']}\n"
                f"STRENGTHS:{result['strengths']}\n"
                f"IMPROVEMENTS:{result['improvements']}\n"
                f"SUMMARY:{result['summary']}\n"
                f"RECOMMENDATION:{result['recommendation']}"
                )
            application.save()

            messages.success(request,
                f'Resume screened successfully! '
                f'AI Score: {result["score"]}/100')
            return redirect('ai_rankings', drive_pk=job_drive.pk)

        except Exception as e:
            messages.error(request, f'Screening failed: {str(e)}')
            return redirect('application_list')

    return render(request, 'placement/screen_resume.html', {
        'application': application,
        'student': student,
        'job_drive': job_drive,
    })


@staff_required
def ai_rankings(request, drive_pk):
    job_drive = get_object_or_404(JobDrive, pk=drive_pk)
    applications = Application.objects.filter(
        job_drive=job_drive
    ).select_related(
        'student__user', 'student__branch'
    ).order_by('-ai_score')

    screened = applications.filter(
        ai_score__isnull=False
    ).count()
    total = applications.count()

    return render(request, 'placement/ai_rankings.html', {
        'job_drive': job_drive,
        'applications': applications,
        'screened': screened,
        'total': total,
    })
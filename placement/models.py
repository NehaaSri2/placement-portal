from django.db import models
from django.contrib.auth.models import User


# Branch Model
class Branch(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


# Student Model
class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    roll_number = models.CharField(max_length=20, unique=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    year = models.IntegerField(default=3)
    cgpa = models.FloatField(default=0.0)
    phone = models.CharField(max_length=15, blank=True)
    resume = models.FileField(upload_to='resumes/', blank=True, null=True)
    photo = models.ImageField(upload_to='photos/', blank=True, null=True)
    is_placed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.roll_number})"


# Company Model
class Company(models.Model):
    name = models.CharField(max_length=200)
    domain = models.CharField(max_length=100)
    hr_name = models.CharField(max_length=100)
    hr_email = models.EmailField()
    hr_phone = models.CharField(max_length=15, blank=True)
    logo = models.ImageField(upload_to='logos/', blank=True, null=True)
    website = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# Job Drive Model
class JobDrive(models.Model):
    STATUS_CHOICES = [
        ('upcoming', 'Upcoming'),
        ('ongoing', 'Ongoing'),
        ('completed', 'Completed'),
    ]
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    package = models.FloatField(help_text='Package in LPA')
    eligibility_cgpa = models.FloatField(default=6.0)
    eligible_branches = models.ManyToManyField(Branch)
    drive_date = models.DateField()
    last_date_to_apply = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='upcoming'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.company.name} — {self.title}"


# Application Model
class Application(models.Model):
    STATUS_CHOICES = [
        ('applied', 'Applied'),
        ('shortlisted', 'Shortlisted'),
        ('selected', 'Selected'),
        ('rejected', 'Rejected'),
    ]
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    job_drive = models.ForeignKey(JobDrive, on_delete=models.CASCADE)
    applied_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='applied'
    )
    ai_score = models.FloatField(null=True, blank=True)
    ai_feedback = models.TextField(null=True, blank=True)

    class Meta:
        unique_together = ('student', 'job_drive')

    def __str__(self):
        return f"{self.student} → {self.job_drive}"

# Notification Model
class Notification(models.Model):
    TYPE_CHOICES = [
        ('info', 'Info'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('error', 'Error'),
    ]
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    notif_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default='info'
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} — {self.title}'
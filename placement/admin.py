from django.contrib import admin
from .models import Branch, Student, Company, JobDrive, Application
from .models import Branch, Student, Company, JobDrive, Application, Notification

admin.site.register(Branch)
admin.site.register(Student)
admin.site.register(Company)
admin.site.register(JobDrive)
admin.site.register(Application)
admin.site.register(Notification)
from django.contrib import admin
from django import forms
from django.db import models

from accounts.models import User

from .models import (
    Guardian,
    Student,
    StudentEnrolment,
    StudentGuardian,
    StudentMovement,
)


class StudentDataAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser or request.user.role in (
            User.Role.ADMIN,
            User.Role.HEADTEACHER,
        )

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Student)
class StudentAdmin(StudentDataAdmin):
    list_display = ('admission_number', 'first_name', 'last_name', 'school', 'is_active')
    list_filter = ('school', 'is_active', 'gender')
    search_fields = ('admission_number', 'first_name', 'middle_name', 'last_name')
    formfield_overrides = {
        models.ImageField: {'widget': forms.FileInput(attrs={'accept': 'image/*'})},
    }


@admin.register(Guardian)
class GuardianAdmin(StudentDataAdmin):
    list_display = ('first_name', 'last_name', 'telephone', 'email')
    search_fields = ('first_name', 'last_name', 'telephone', 'email')


@admin.register(StudentGuardian)
class StudentGuardianAdmin(StudentDataAdmin):
    list_display = ('student', 'guardian', 'relationship', 'is_primary', 'is_emergency_contact')
    list_filter = ('relationship', 'is_primary', 'is_emergency_contact')


@admin.register(StudentEnrolment)
class StudentEnrolmentAdmin(StudentDataAdmin):
    list_display = ('student', 'academic_year', 'grade', 'stream', 'status')
    list_filter = ('academic_year', 'grade', 'stream', 'status')
    search_fields = ('student__admission_number', 'student__first_name', 'student__last_name')
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(StudentMovement)
class StudentMovementAdmin(StudentDataAdmin):
    list_display = ('student', 'effective_date', 'new_grade', 'new_stream', 'academic_year', 'performed_by')
    list_filter = ('academic_year', 'new_grade', 'effective_date')
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

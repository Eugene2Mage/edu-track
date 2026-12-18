from django.contrib import admin

from .models import AcademicYear, ClassSubject, Grade, School, Stream, Subject, Term


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'county', 'telephone', 'is_active')
    search_fields = ('name', 'code', 'county', 'sub_county')
    list_filter = ('is_active', 'county')

    def has_add_permission(self, request):
        return not School.objects.exists() and super().has_add_permission(request)


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ('school', 'name', 'start_date', 'end_date', 'is_active')
    list_filter = ('school', 'is_active')
    search_fields = ('name', 'school__name')


@admin.register(Term)
class TermAdmin(admin.ModelAdmin):
    list_display = ('academic_year', 'name', 'start_date', 'end_date', 'is_active')
    list_filter = ('academic_year__school', 'academic_year', 'is_active')


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ('school', 'name', 'level_order', 'education_level', 'is_active')
    list_filter = ('school', 'education_level', 'is_active')
    search_fields = ('name',)


@admin.register(Stream)
class StreamAdmin(admin.ModelAdmin):
    list_display = ('school', 'grade', 'name', 'class_teacher', 'capacity', 'is_active')
    list_filter = ('school', 'grade', 'is_active')
    search_fields = ('name', 'grade__name', 'class_teacher__username')


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('school', 'name', 'code', 'education_level', 'is_active')
    list_filter = ('school', 'education_level', 'is_active')
    search_fields = ('name', 'code')


@admin.register(ClassSubject)
class ClassSubjectAdmin(admin.ModelAdmin):
    list_display = ('grade', 'subject', 'teacher', 'academic_year', 'is_active')
    list_filter = ('grade__school', 'grade', 'academic_year', 'is_active')
    search_fields = ('grade__name', 'subject__name', 'teacher__username')

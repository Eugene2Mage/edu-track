from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from accounts.access import role_required
from accounts.models import User

from .access import academic_structure_manager_required, can_manage_academic_structure
from .forms import (
    AcademicYearForm,
    ClassSubjectForm,
    GradeForm,
    SchoolForm,
    StreamForm,
    SubjectForm,
    TermForm,
)
from .models import AcademicYear, ClassSubject, Grade, School, Stream, Subject, Term


VIEW_ROLES = tuple(User.Role.values)
STRUCTURES = {
    'academic-years': {
        'title': 'Academic years',
        'model': AcademicYear,
        'form': AcademicYearForm,
        'search': ('name', 'school__name'),
        'columns': ('name', 'school', 'start_date', 'end_date', 'is_active'),
    },
    'terms': {
        'title': 'Terms',
        'model': Term,
        'form': TermForm,
        'search': ('name', 'academic_year__name'),
        'columns': ('name', 'academic_year', 'start_date', 'end_date', 'is_active'),
    },
    'grades': {
        'title': 'Grades',
        'model': Grade,
        'form': GradeForm,
        'search': ('name', 'education_level'),
        'columns': ('name', 'level_order', 'education_level', 'school', 'is_active'),
    },
    'streams': {
        'title': 'Streams',
        'model': Stream,
        'form': StreamForm,
        'search': ('name', 'grade__name', 'class_teacher__username'),
        'columns': ('name', 'grade', 'class_teacher', 'capacity', 'is_active'),
    },
    'subjects': {
        'title': 'Subjects',
        'model': Subject,
        'form': SubjectForm,
        'search': ('name', 'code', 'education_level'),
        'columns': ('name', 'code', 'education_level', 'school', 'is_active'),
    },
    'class-subjects': {
        'title': 'Class subject assignments',
        'model': ClassSubject,
        'form': ClassSubjectForm,
        'search': ('grade__name', 'subject__name', 'teacher__username'),
        'columns': ('grade', 'subject', 'teacher', 'academic_year', 'is_active'),
    },
}


def _structure(resource):
    if resource not in STRUCTURES:
        raise PermissionDenied
    return STRUCTURES[resource]


def _teacher_scope(queryset, resource, user):
    if user.role != User.Role.TEACHER or user.is_superuser:
        return queryset
    if resource == 'grades':
        return queryset.filter(
            Q(streams__class_teacher=user) | Q(class_subjects__teacher=user)
        ).distinct()
    if resource == 'streams':
        return queryset.filter(
            Q(class_teacher=user) | Q(grade__class_subjects__teacher=user)
        ).distinct()
    if resource == 'subjects':
        return queryset.filter(grade_assignments__teacher=user).distinct()
    if resource == 'class-subjects':
        return queryset.filter(teacher=user)
    return queryset.none()


@role_required(*VIEW_ROLES)
@require_http_methods(['GET'])
def school_profile(request):
    school_id = request.GET.get('school', '').strip()
    school = School.objects.filter(pk=school_id).first() if school_id.isdigit() else School.objects.first()
    return render(request, 'schools/profile.html', {
        'school': school,
        'schools': School.objects.all(),
    })


@role_required(User.Role.ADMIN)
@require_http_methods(['GET', 'POST'])
def school_edit(request, pk=None):
    school = get_object_or_404(School, pk=pk) if pk is not None else School.objects.first()
    form = SchoolForm(request.POST or None, request.FILES or None, instance=school)
    if request.method == 'POST' and form.is_valid():
        if school is None and School.objects.exists():
            raise PermissionDenied
        form.save()
        messages.success(request, 'School profile saved.')
        return redirect(f'{reverse("schools:school_profile")}?school={school.pk}')
    return render(request, 'schools/form.html', {
        'form': form,
        'title': 'School profile',
        'cancel_url': 'schools:school_profile',
        'profile_school_id': school.pk if school else None,
    })


@role_required(*VIEW_ROLES)
@require_http_methods(['GET'])
def structure_list(request, resource):
    config = _structure(resource)
    queryset = config['model'].objects.all()
    if resource == 'academic-years':
        queryset = queryset.select_related('school')
    elif resource == 'terms':
        queryset = queryset.select_related('academic_year', 'academic_year__school')
    elif resource in ('grades', 'subjects'):
        queryset = queryset.select_related('school')
    elif resource == 'streams':
        queryset = queryset.select_related('school', 'grade', 'class_teacher')
    else:
        queryset = queryset.select_related('grade', 'subject', 'teacher', 'academic_year')
    queryset = _teacher_scope(queryset, resource, request.user)

    search = request.GET.get('search', '').strip()
    if search:
        search_query = Q()
        for field in config['search']:
            search_query |= Q(**{f'{field}__icontains': search})
        queryset = queryset.filter(search_query)
    status = request.GET.get('status', '')
    if status in ('active', 'inactive'):
        queryset = queryset.filter(is_active=(status == 'active'))

    page_obj = Paginator(queryset, 15).get_page(request.GET.get('page'))
    return render(request, 'schools/structure_list.html', {
        'resource': resource,
        'title': config['title'],
        'columns': config['columns'],
        'page_obj': page_obj,
        'search': search,
        'status': status,
        'can_manage': can_manage_academic_structure(request.user),
    })


@academic_structure_manager_required
@require_http_methods(['GET', 'POST'])
def structure_form(request, resource, pk=None):
    config = _structure(resource)
    instance = get_object_or_404(config['model'], pk=pk) if pk is not None else None
    initial = {'school': School.objects.first()} if resource == 'academic-years' and instance is None else None
    form = config['form'](request.POST or None, instance=instance, initial=initial)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'{config["title"]} saved.')
        return redirect('schools:structure_list', resource=resource)
    return render(request, 'schools/form.html', {
        'form': form,
        'title': f'Edit {config["title"]}' if instance else f'Add {config["title"]}',
        'resource': resource,
    })


@academic_structure_manager_required
@require_POST
def toggle_active(request, resource, pk):
    config = _structure(resource)
    obj = get_object_or_404(config['model'], pk=pk)
    with transaction.atomic():
        if resource == 'academic-years' and not obj.is_active:
            AcademicYear.objects.filter(school=obj.school, is_active=True).exclude(pk=obj.pk).update(is_active=False)
        elif resource == 'terms' and not obj.is_active:
            Term.objects.filter(academic_year=obj.academic_year, is_active=True).exclude(pk=obj.pk).update(is_active=False)
        obj.is_active = not obj.is_active
        obj.save(update_fields=('is_active',))
    messages.success(request, f'{config["title"]} status updated.')
    return redirect('schools:structure_list', resource=resource)

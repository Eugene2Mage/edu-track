import mimetypes

from django.contrib import messages
from django.http import FileResponse, Http404
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import User
from schools.models import AcademicYear, Grade, School, Stream

from .access import student_manager_required, student_view_required
from .forms import (
    GuardianFormSet,
    StudentMovementForm,
    StudentRegistrationForm,
    StudentUpdateForm,
)
from .models import Student, StudentEnrolment, StudentGuardian
from .services import attach_guardians, change_student_placement


MANAGER_ROLES = (User.Role.ADMIN, User.Role.HEADTEACHER)


def _add_validation_error(form, error):
    if hasattr(error, 'error_dict'):
        for field_name, errors in error.error_dict.items():
            target_field = field_name if field_name in form.fields else None
            for field_error in errors:
                form.add_error(target_field, field_error)
    else:
        form.add_error(None, error)


def _placement_options(school_queryset):
    options = []
    for school in school_queryset:
        years = AcademicYear.objects.filter(
            school=school,
            is_active=True,
        ).order_by('-start_date')
        grades = Grade.objects.filter(
            school=school,
            is_active=True,
        ).order_by('level_order')
        streams = Stream.objects.filter(
            school=school,
            grade__is_active=True,
            is_active=True,
        ).select_related('grade').order_by('grade__level_order', 'name')
        options.append({
            'id': school.pk,
            'years': [{'id': year.pk, 'label': year.name} for year in years],
            'grades': [{'id': grade.pk, 'label': grade.name} for grade in grades],
            'streams': [
                {
                    'id': stream.pk,
                    'grade_id': stream.grade_id,
                    'label': f'{stream.grade.name} {stream.name}',
                }
                for stream in streams
            ],
        })
    return options


def _student_queryset_for_user(user):
    queryset = Student.objects.select_related('school')
    if user.role == User.Role.TEACHER and not user.is_superuser:
        queryset = queryset.filter(
            enrolments__status=StudentEnrolment.Status.ACTIVE,
        ).filter(
            Q(enrolments__stream__class_teacher=user)
            | Q(enrolments__grade__class_subjects__teacher=user)
        )
    return queryset.distinct()


@student_view_required
@require_http_methods(['GET'])
def student_list(request):
    visible_students = _student_queryset_for_user(request.user)
    school_id = request.GET.get('school', '').strip()
    if school_id.isdigit():
        visible_students = visible_students.filter(school_id=int(school_id))

    total_students = visible_students.count()
    active_students = visible_students.filter(is_active=True).count()
    inactive_students = visible_students.filter(is_active=False).count()
    active_year_students = visible_students.filter(
        enrolments__status=StudentEnrolment.Status.ACTIVE,
        enrolments__academic_year__is_active=True,
    ).distinct().count()
    grades_summary = (
        StudentEnrolment.objects.filter(
            student__in=visible_students,
            status=StudentEnrolment.Status.ACTIVE,
            student__is_active=True,
        )
        .values('grade__name', 'grade__level_order')
        .annotate(student_count=Count('student_id', distinct=True))
        .order_by('grade__level_order')
    )

    queryset = visible_students.prefetch_related(
        Prefetch(
            'enrolments',
            queryset=StudentEnrolment.objects.select_related(
                'academic_year', 'grade', 'stream'
            ).order_by('-academic_year__start_date'),
            to_attr='ordered_enrolments',
        )
    )
    search = request.GET.get('search', '').strip()
    if search:
        queryset = queryset.filter(
            Q(admission_number__icontains=search)
            | Q(first_name__icontains=search)
            | Q(middle_name__icontains=search)
            | Q(last_name__icontains=search)
        )
    status = request.GET.get('status', '')
    if status in ('active', 'inactive'):
        queryset = queryset.filter(is_active=(status == 'active'))

    grade_id = request.GET.get('grade', '').strip()
    if grade_id.isdigit():
        queryset = queryset.filter(
            enrolments__status=StudentEnrolment.Status.ACTIVE,
            enrolments__grade_id=int(grade_id),
        )
    stream_id = request.GET.get('stream', '').strip()
    if stream_id.isdigit():
        queryset = queryset.filter(
            enrolments__status=StudentEnrolment.Status.ACTIVE,
            enrolments__stream_id=int(stream_id),
        )
    year_id = request.GET.get('academic_year', '').strip()
    if year_id.isdigit():
        queryset = queryset.filter(
            enrolments__status=StudentEnrolment.Status.ACTIVE,
            enrolments__academic_year_id=int(year_id),
        )

    queryset = queryset.distinct()
    page_obj = Paginator(queryset.order_by('last_name', 'first_name'), 20).get_page(
        request.GET.get('page')
    )
    scope_ids = visible_students.values('pk')
    return render(request, 'students/student_list.html', {
        'page_obj': page_obj,
        'search': search,
        'status': status,
        'selected_school': school_id,
        'selected_grade': grade_id,
        'selected_stream': stream_id,
        'selected_year': year_id,
        'schools': School.objects.filter(students__in=scope_ids).distinct().order_by('name'),
        'grades': Grade.objects.filter(student_enrolments__student__in=scope_ids).distinct().order_by('level_order'),
        'streams': Stream.objects.filter(student_enrolments__student__in=scope_ids).distinct().order_by('grade__level_order', 'name'),
        'academic_years': AcademicYear.objects.filter(student_enrolments__student__in=scope_ids).distinct().order_by('-start_date'),
        'total_students': total_students,
        'active_students': active_students,
        'inactive_students': inactive_students,
        'active_year_students': active_year_students,
        'grades_summary': grades_summary,
        'can_manage': request.user.is_superuser or request.user.role in MANAGER_ROLES,
    })


@student_manager_required
@require_http_methods(['GET', 'POST'])
def student_create(request):
    school = School.objects.filter(is_active=True).first()
    initial = {
        'school': school,
        'academic_year': AcademicYear.objects.filter(school=school, is_active=True).first() if school else None,
    }
    form = StudentRegistrationForm(
        request.POST or None,
        request.FILES or None,
        initial=initial,
    )
    guardian_formset = GuardianFormSet(request.POST or None, prefix='guardians')

    if request.method == 'POST' and form.is_valid() and guardian_formset.is_valid():
        try:
            with transaction.atomic():
                student = form.save()
                year = form.cleaned_data['academic_year']
                enrolment_date = max(student.date_of_admission, year.start_date)
                enrolment = StudentEnrolment(
                    student=student,
                    academic_year=year,
                    grade=form.cleaned_data['grade'],
                    stream=form.cleaned_data['stream'],
                    enrolment_date=enrolment_date,
                    status=StudentEnrolment.Status.ACTIVE,
                )
                enrolment.full_clean()
                enrolment.save()
                attach_guardians(student, guardian_formset)
        except ValidationError as error:
            _add_validation_error(form, error)
        else:
            messages.success(request, f'{student.full_name} was registered successfully.')
            return redirect('students:student_profile', pk=student.pk)

    return render(request, 'students/student_form.html', {
        'form': form,
        'guardian_formset': guardian_formset,
        'title': 'Register student',
        'placement_options': _placement_options(School.objects.filter(is_active=True)),
    })


@student_manager_required
@require_http_methods(['GET', 'POST'])
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    form = StudentUpdateForm(
        request.POST or None,
        request.FILES or None,
        instance=student,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'{student.full_name} was updated.')
        return redirect('students:student_profile', pk=student.pk)
    return render(request, 'students/student_edit.html', {
        'student': student,
        'form': form,
    })


@student_view_required
@require_http_methods(['GET'])
def student_profile(request, pk):
    queryset = _student_queryset_for_user(request.user)
    student = get_object_or_404(queryset, pk=pk)
    can_view_sensitive = request.user.is_superuser or request.user.role in MANAGER_ROLES
    enrolments = student.enrolments.select_related(
        'academic_year', 'grade', 'stream'
    ).order_by('-academic_year__start_date', '-created_at')
    movements = student.movements.select_related(
        'previous_grade', 'previous_stream', 'new_grade', 'new_stream',
        'academic_year', 'performed_by',
    )
    guardian_links = (
        student.guardian_links.select_related('guardian')
        if can_view_sensitive
        else StudentGuardian.objects.none()
    )
    return render(request, 'students/student_profile.html', {
        'student': student,
        'enrolments': enrolments,
        'current_enrolment': enrolments.filter(
            status=StudentEnrolment.Status.ACTIVE
        ).first(),
        'movements': movements,
        'guardian_links': guardian_links,
        'can_view_sensitive': can_view_sensitive,
        'can_manage': request.user.is_superuser or request.user.role in MANAGER_ROLES,
    })


@student_view_required
@require_http_methods(['GET'])
def student_photo(request, pk):
    student = get_object_or_404(_student_queryset_for_user(request.user), pk=pk)
    if not student.profile_photo:
        raise Http404

    content_type = mimetypes.guess_type(student.profile_photo.name)[0] or 'application/octet-stream'
    response = FileResponse(student.profile_photo.open('rb'), content_type=content_type)
    response['Cache-Control'] = 'private, no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@student_manager_required
@require_POST
def student_toggle_status(request, pk):
    student = get_object_or_404(Student, pk=pk)
    student.is_active = not student.is_active
    student.save(update_fields=('is_active', 'updated_at'))
    messages.success(request, f'{student.full_name} status updated.')
    return redirect('students:student_profile', pk=student.pk)


@student_manager_required
@require_http_methods(['GET', 'POST'])
def student_change_placement(request, pk):
    student = get_object_or_404(Student, pk=pk)
    initial = {
        'academic_year': AcademicYear.objects.filter(
            school=student.school,
            is_active=True,
        ).first(),
    }
    form = StudentMovementForm(request.POST or None, student=student, initial=initial)
    if request.method == 'POST' and form.is_valid():
        try:
            change_student_placement(
                student=student,
                academic_year=form.cleaned_data['academic_year'],
                grade=form.cleaned_data['grade'],
                stream=form.cleaned_data['stream'],
                effective_date=form.cleaned_data['effective_date'],
                reason=form.cleaned_data['reason'],
                performed_by=request.user,
            )
        except ValidationError as error:
            _add_validation_error(form, error)
        else:
            messages.success(request, 'Student placement updated and history recorded.')
            return redirect('students:student_profile', pk=student.pk)
    return render(request, 'students/placement_form.html', {
        'student': student,
        'form': form,
        'placement_options': _placement_options(School.objects.filter(pk=student.school_id)),
    })

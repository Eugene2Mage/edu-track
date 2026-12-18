from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Guardian, StudentEnrolment, StudentGuardian, StudentMovement


def _guardian_for_form(data):
    identity = {
        'first_name__iexact': data['first_name'].strip(),
        'middle_name__iexact': data.get('middle_name', '').strip(),
        'last_name__iexact': data['last_name'].strip(),
        'telephone': data['telephone'].strip(),
    }
    guardian = Guardian.objects.filter(**identity).first()
    if guardian:
        return guardian

    return Guardian.objects.create(
        first_name=data['first_name'].strip(),
        middle_name=data.get('middle_name', '').strip(),
        last_name=data['last_name'].strip(),
        telephone=data['telephone'].strip(),
        alternative_telephone=data.get('alternative_telephone', '').strip(),
        email=data.get('email', '').strip(),
        address=data.get('address', '').strip(),
        occupation=data.get('occupation', '').strip(),
    )


@transaction.atomic
def attach_guardians(student, guardian_formset):
    for form in guardian_formset:
        data = form.cleaned_data
        if not data:
            continue
        guardian = _guardian_for_form(data)
        StudentGuardian.objects.get_or_create(
            student=student,
            guardian=guardian,
            defaults={
                'relationship': data['relationship'].strip(),
                'relationship_description': data.get('relationship_description', '').strip(),
                'is_primary': data.get('is_primary', False),
                'is_emergency_contact': data.get('is_emergency_contact', False),
            },
        )


@transaction.atomic
def change_student_placement(
    *,
    student,
    academic_year,
    grade,
    stream,
    effective_date,
    reason,
    performed_by,
):
    current = (
        StudentEnrolment.objects.select_for_update()
        .filter(student=student, status=StudentEnrolment.Status.ACTIVE)
        .select_related('academic_year', 'grade', 'stream')
        .order_by('-academic_year__start_date', '-created_at')
        .first()
    )
    if current is None:
        raise ValidationError('The student has no active enrolment to move from.')
    if not student.is_active:
        raise ValidationError('An inactive student cannot be moved.')
    if academic_year.start_date < current.academic_year.start_date:
        raise ValidationError('A student cannot be moved into an earlier academic year.')
    if effective_date < current.enrolment_date:
        raise ValidationError('The effective date cannot be before the current enrolment date.')
    if grade.level_order < current.grade.level_order:
        raise ValidationError('A placement change cannot move a student to a lower grade.')
    if current.academic_year_id == academic_year.pk and current.grade_id == grade.pk and current.stream_id == stream.pk:
        raise ValidationError('Choose a different grade or stream for the placement change.')

    movement = StudentMovement(
        student=student,
        previous_grade=current.grade,
        previous_stream=current.stream,
        new_grade=grade,
        new_stream=stream,
        academic_year=academic_year,
        effective_date=effective_date,
        reason=reason.strip(),
        performed_by=performed_by,
    )
    movement.full_clean()

    current.status = (
        StudentEnrolment.Status.TRANSFERRED
        if current.academic_year_id == academic_year.pk
        else StudentEnrolment.Status.COMPLETED
    )
    current.save(update_fields=('status', 'updated_at'))

    enrolment = StudentEnrolment(
        student=student,
        academic_year=academic_year,
        grade=grade,
        stream=stream,
        enrolment_date=effective_date,
        status=StudentEnrolment.Status.ACTIVE,
        remarks=f'Placement change: {reason.strip()}',
    )
    enrolment.full_clean()
    enrolment.save()
    movement.save()
    return enrolment, movement

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from schools.models import AcademicYear, Grade, School, Stream

from .storage import PrivateStudentPhotoStorage


class Student(models.Model):
    class Gender(models.TextChoices):
        FEMALE = 'FEMALE', 'Female'
        MALE = 'MALE', 'Male'
        OTHER = 'OTHER', 'Other'
        NOT_SPECIFIED = 'NOT_SPECIFIED', 'Prefer not to say'

    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name='students')
    admission_number = models.CharField(max_length=40)
    first_name = models.CharField(max_length=80)
    middle_name = models.CharField(max_length=80, blank=True)
    last_name = models.CharField(max_length=80)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=20, choices=Gender.choices)
    date_of_admission = models.DateField()
    profile_photo = models.ImageField(
        upload_to='student-photos/',
        storage=PrivateStudentPhotoStorage(),
        blank=True,
    )
    previous_school = models.CharField(max_length=200, blank=True)
    special_notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('last_name', 'first_name', 'admission_number')
        constraints = [
            models.UniqueConstraint(
                fields=('school', 'admission_number'),
                name='unique_student_admission_number_per_school',
            ),
        ]
        indexes = [
            models.Index(fields=('school', 'is_active'), name='student_school_active_idx'),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.date_of_birth and self.date_of_birth > timezone.localdate():
            errors['date_of_birth'] = 'Date of birth cannot be in the future.'
        if (
            self.date_of_birth
            and self.date_of_admission
            and self.date_of_birth > self.date_of_admission
        ):
            errors['date_of_birth'] = 'Date of birth must be before the admission date.'
        if errors:
            raise ValidationError(errors)

    @property
    def full_name(self):
        return ' '.join(filter(None, (self.first_name, self.middle_name, self.last_name)))

    def __str__(self):
        return f'{self.full_name} ({self.admission_number})'

    @property
    def current_enrolment(self):
        if hasattr(self, 'ordered_enrolments'):
            return next(
                (record for record in self.ordered_enrolments if record.status == StudentEnrolment.Status.ACTIVE),
                None,
            )
        return (
            self.enrolments.filter(status=StudentEnrolment.Status.ACTIVE)
            .select_related('academic_year', 'grade', 'stream')
            .order_by('-academic_year__start_date')
            .first()
        )


class Guardian(models.Model):
    first_name = models.CharField(max_length=80)
    middle_name = models.CharField(max_length=80, blank=True)
    last_name = models.CharField(max_length=80)
    telephone = models.CharField(max_length=40)
    alternative_telephone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    occupation = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('last_name', 'first_name')

    @property
    def full_name(self):
        return ' '.join(filter(None, (self.first_name, self.middle_name, self.last_name)))

    def __str__(self):
        return self.full_name


class StudentGuardian(models.Model):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='guardian_links')
    guardian = models.ForeignKey(Guardian, on_delete=models.PROTECT, related_name='student_links')
    relationship = models.CharField(max_length=80)
    relationship_description = models.CharField(max_length=160, blank=True)
    is_primary = models.BooleanField(default=False)
    is_emergency_contact = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('student', 'guardian'),
                name='unique_guardian_link_per_student',
            ),
            models.UniqueConstraint(
                fields=('student',),
                condition=Q(is_primary=True),
                name='one_primary_guardian_per_student',
            ),
            models.UniqueConstraint(
                fields=('student',),
                condition=Q(is_emergency_contact=True),
                name='one_emergency_guardian_per_student',
            ),
        ]

    def __str__(self):
        return f'{self.guardian} ({self.relationship})'


class StudentEnrolment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'
        TRANSFERRED = 'TRANSFERRED', 'Transferred'
        WITHDRAWN = 'WITHDRAWN', 'Withdrawn'

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='enrolments')
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='student_enrolments',
    )
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name='student_enrolments')
    stream = models.ForeignKey(Stream, on_delete=models.PROTECT, related_name='student_enrolments')
    enrolment_date = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-academic_year__start_date', 'grade__level_order', 'student__last_name')
        constraints = [
            models.UniqueConstraint(
                fields=('student', 'academic_year'),
                condition=Q(status='ACTIVE'),
                name='one_active_enrolment_per_student_year',
            ),
        ]
        indexes = [
            models.Index(fields=('academic_year', 'grade', 'stream'), name='enrolment_placement_idx'),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.student_id and self.grade_id and self.student.school_id != self.grade.school_id:
            errors['grade'] = 'The grade must belong to the student school.'
        if self.student_id and self.academic_year_id:
            if self.student.school_id != self.academic_year.school_id:
                errors['academic_year'] = 'The academic year must belong to the student school.'
        if self.grade_id and self.stream_id and self.stream.grade_id != self.grade_id:
            errors['stream'] = 'The selected stream belongs to a different grade.'
        if self.student_id and self.stream_id and self.student.school_id != self.stream.school_id:
            errors['stream'] = 'The stream must belong to the student school.'
        if self.student_id and self.enrolment_date and self.enrolment_date < self.student.date_of_admission:
            errors['enrolment_date'] = 'Enrolment date cannot be before the student admission date.'
        if self.academic_year_id and self.enrolment_date:
            if not self.academic_year.start_date <= self.enrolment_date <= self.academic_year.end_date:
                errors['enrolment_date'] = 'Enrolment date must fall within the academic year.'
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.student} - {self.academic_year.name} - {self.grade.name} {self.stream.name}'


class StudentMovement(models.Model):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='movements')
    previous_grade = models.ForeignKey(
        Grade,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='outgoing_student_movements',
    )
    previous_stream = models.ForeignKey(
        Stream,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='outgoing_student_movements',
    )
    new_grade = models.ForeignKey(
        Grade,
        on_delete=models.PROTECT,
        related_name='incoming_student_movements',
    )
    new_stream = models.ForeignKey(
        Stream,
        on_delete=models.PROTECT,
        related_name='incoming_student_movements',
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='student_movements',
    )
    effective_date = models.DateField()
    reason = models.CharField(max_length=255)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='student_movements',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-effective_date', '-created_at')

    def clean(self):
        super().clean()
        errors = {}
        if self.previous_grade_id and self.previous_stream_id:
            if self.previous_stream.grade_id != self.previous_grade_id:
                errors['previous_stream'] = 'The previous stream must belong to the previous grade.'
        if self.previous_grade_id and self.student_id:
            if self.previous_grade.school_id != self.student.school_id:
                errors['previous_grade'] = 'The previous grade must belong to the student school.'
        if self.student_id and self.new_grade_id and self.student.school_id != self.new_grade.school_id:
            errors['new_grade'] = 'The new grade must belong to the student school.'
        if self.new_grade_id and self.new_stream_id and self.new_stream.grade_id != self.new_grade_id:
            errors['new_stream'] = 'The new stream must belong to the new grade.'
        if self.student_id and self.academic_year_id:
            if self.student.school_id != self.academic_year.school_id:
                errors['academic_year'] = 'The academic year must belong to the student school.'
        if self.effective_date and self.academic_year_id:
            if not self.academic_year.start_date <= self.effective_date <= self.academic_year.end_date:
                errors['effective_date'] = 'Effective date must fall within the academic year.'
        if self.student_id and self.effective_date:
            if self.effective_date < self.student.date_of_admission:
                errors['effective_date'] = 'Effective date cannot be before the student admission date.'
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.student} moved to {self.new_grade.name} {self.new_stream.name}'

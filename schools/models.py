from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class School(models.Model):
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=30, unique=True)
    registration_number = models.CharField(max_length=80, blank=True)
    logo = models.ImageField(upload_to='school-logos/', blank=True)
    physical_address = models.CharField(max_length=255)
    county = models.CharField(max_length=100)
    sub_county = models.CharField(max_length=100)
    telephone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    postal_address = models.CharField(max_length=100, blank=True)
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ('name',)
        verbose_name_plural = 'schools'

    def __str__(self):
        return self.name


class AcademicYear(models.Model):
    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name='academic_years')
    name = models.CharField(max_length=20)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-start_date',)
        permissions = (
            ('manage_academic_structure', 'Can manage school academic structures'),
        )
        constraints = [
            models.UniqueConstraint(fields=('school', 'name'), name='unique_academic_year_per_school'),
            models.UniqueConstraint(
                fields=('school',),
                condition=Q(is_active=True),
                name='one_active_academic_year_per_school',
            ),
        ]

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date': 'End date must be on or after the start date.'})

    def __str__(self):
        return f'{self.name} - {self.school.name}'


class Term(models.Model):
    class Name(models.TextChoices):
        TERM_1 = 'TERM_1', 'Term 1'
        TERM_2 = 'TERM_2', 'Term 2'
        TERM_3 = 'TERM_3', 'Term 3'

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='terms')
    name = models.CharField(max_length=10, choices=Name.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=False)

    class Meta:
        ordering = ('start_date',)
        constraints = [
            models.UniqueConstraint(
                fields=('academic_year', 'name'),
                name='unique_term_per_academic_year',
            ),
            models.UniqueConstraint(
                fields=('academic_year',),
                condition=Q(is_active=True),
                name='one_active_term_per_academic_year',
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.start_date and self.end_date and self.end_date < self.start_date:
            errors['end_date'] = 'End date must be on or after the start date.'
        if self.academic_year_id and self.start_date and self.end_date:
            year = self.academic_year
            if self.start_date < year.start_date or self.end_date > year.end_date:
                errors['start_date'] = 'Term dates must fall within the academic year.'
        if errors:
            raise ValidationError(errors)

    @property
    def school(self):
        return self.academic_year.school

    def __str__(self):
        return f'{self.get_name_display()} - {self.academic_year}'


class Grade(models.Model):
    class EducationLevel(models.TextChoices):
        PRE_PRIMARY = 'PRE_PRIMARY', 'Pre-Primary'
        PRIMARY = 'PRIMARY', 'Primary'
        JUNIOR_SCHOOL = 'JUNIOR_SCHOOL', 'Junior School'

    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name='grades')
    name = models.CharField(max_length=60)
    level_order = models.PositiveSmallIntegerField()
    education_level = models.CharField(max_length=20, choices=EducationLevel.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ('level_order', 'name')
        constraints = [
            models.UniqueConstraint(fields=('school', 'name'), name='unique_grade_name_per_school'),
            models.UniqueConstraint(fields=('school', 'level_order'), name='unique_grade_order_per_school'),
        ]

    def __str__(self):
        return self.name


class Stream(models.Model):
    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name='streams')
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name='streams')
    name = models.CharField(max_length=60)
    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='managed_streams',
    )
    capacity = models.PositiveSmallIntegerField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ('grade__level_order', 'name')
        constraints = [
            models.UniqueConstraint(fields=('grade', 'name'), name='unique_stream_name_per_grade'),
        ]

    def clean(self):
        super().clean()
        if self.school_id and self.grade_id and self.school_id != self.grade.school_id:
            raise ValidationError({'grade': 'The selected grade belongs to a different school.'})

    def __str__(self):
        return f'{self.grade.name} {self.name}'


class Subject(models.Model):
    class EducationLevel(models.TextChoices):
        PRE_PRIMARY = 'PRE_PRIMARY', 'Pre-Primary'
        PRIMARY = 'PRIMARY', 'Primary'
        JUNIOR_SCHOOL = 'JUNIOR_SCHOOL', 'Junior School'

    school = models.ForeignKey(School, on_delete=models.PROTECT, related_name='subjects')
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    education_level = models.CharField(max_length=20, choices=EducationLevel.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ('name',)
        constraints = [
            models.UniqueConstraint(fields=('school', 'code'), name='unique_subject_code_per_school'),
        ]

    def __str__(self):
        return f'{self.code} - {self.name}'


class ClassSubject(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name='class_subjects')
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name='grade_assignments')
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='subject_assignments',
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name='class_subjects',
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ('grade__level_order', 'subject__name')
        constraints = [
            models.UniqueConstraint(
                fields=('grade', 'subject', 'academic_year'),
                condition=Q(academic_year__isnull=False),
                name='unique_grade_subject_per_year',
            ),
            models.UniqueConstraint(
                fields=('grade', 'subject'),
                condition=Q(academic_year__isnull=True),
                name='unique_grade_subject_without_year',
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.grade_id and self.subject_id:
            if self.grade.school_id != self.subject.school_id:
                errors['subject'] = 'The subject must belong to the grade school.'
            if self.grade.education_level != self.subject.education_level:
                errors['subject'] = 'The subject and grade must use the same education level.'
        if self.grade_id and self.academic_year_id:
            if self.grade.school_id != self.academic_year.school_id:
                errors['academic_year'] = 'The academic year must belong to the grade school.'
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'{self.grade.name} - {self.subject.name}'

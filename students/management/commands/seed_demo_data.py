from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from schools.models import AcademicYear, ClassSubject, Grade, School, Stream, Subject, Term
from students.models import Guardian, Student, StudentEnrolment, StudentGuardian


class SeedCounts:
    def __init__(self):
        self.created = {}
        self.reused = {}
        self.created_records = set()
        self.reused_records = set()

    def record(self, model_name, created, instance):
        record_key = (model_name, instance.pk)
        if record_key in self.created_records or record_key in self.reused_records:
            return
        if created:
            self.created_records.add(record_key)
            self.created[model_name] = self.created.get(model_name, 0) + 1
        else:
            self.reused_records.add(record_key)
            self.reused[model_name] = self.reused.get(model_name, 0) + 1


class Command(BaseCommand):
    help = 'Create fictional, repeatable KAPSAMBO SCHOOL demonstration data.'

    def handle(self, *args, **options):
        self.counts = SeedCounts()
        self.warnings = []

        with transaction.atomic():
            school, created = School.objects.get_or_create(
                code='KPS-001',
                defaults={
                    'name': 'KAPSAMBO SCHOOL',
                    'registration_number': 'DEMO-KPS-001',
                    'physical_address': '',
                    'county': '',
                    'sub_county': '',
                    'telephone': '',
                    'email': '',
                    'postal_address': '',
                    'is_active': True,
                },
            )
            self.counts.record('School', created, school)
            if not created:
                self.stdout.write('KPS-001 already exists; reusing it without changing its profile.')

            year = self._get_academic_year(school)
            self._get_terms(year)
            grades, streams = self._get_grades_and_streams(school)
            self._get_subjects_and_assignments(school, year, grades)
            self._get_students(school, year, grades, streams)

        self.stdout.write(self.style.SUCCESS('KAPSAMBO SCHOOL demonstration data is ready.'))
        model_names = (
            'School',
            'Academic year',
            'Term',
            'Grade',
            'Stream',
            'Subject',
            'Class subject',
            'Student',
            'Guardian',
            'Student-guardian link',
            'Student enrolment',
        )
        for model_name in model_names:
            created_count = self.counts.created.get(model_name, 0)
            reused_count = self.counts.reused.get(model_name, 0)
            self.stdout.write(
                f'{model_name}: created {created_count}, reused {reused_count}.'
            )
        for warning in self.warnings:
            self.stdout.write(self.style.WARNING(warning))

    def _get_academic_year(self, school):
        existing = AcademicYear.objects.filter(school=school, name='2027').first()
        if existing:
            self.counts.record('Academic year', False, existing)
            return existing

        has_other_active_year = AcademicYear.objects.filter(
            school=school,
            is_active=True,
        ).exists()
        year, created = AcademicYear.objects.get_or_create(
            school=school,
            name='2027',
            defaults={
                'start_date': date(2027, 1, 1),
                'end_date': date(2027, 12, 31),
                'is_active': not has_other_active_year,
            },
        )
        self.counts.record('Academic year', created, year)
        if has_other_active_year:
            self.warnings.append(
                'A different academic year is already active for KPS-001; 2027 was created inactive to preserve it.'
            )
        return year

    def _get_terms(self, year):
        date_ranges = (
            (Term.Name.TERM_1, date(2027, 1, 1), date(2027, 4, 30)),
            (Term.Name.TERM_2, date(2027, 5, 1), date(2027, 8, 31)),
            (Term.Name.TERM_3, date(2027, 9, 1), date(2027, 12, 31)),
        )
        active_term_exists = Term.objects.filter(academic_year=year, is_active=True).exists()
        result = {}
        for name, desired_start, desired_end in date_ranges:
            start_date = max(desired_start, year.start_date)
            end_date = min(desired_end, year.end_date)
            if start_date > end_date:
                self.warnings.append(
                    f'{name.label} could not be seeded because its sample date range is outside the existing 2027 academic year.'
                )
                continue
            term, created = Term.objects.get_or_create(
                academic_year=year,
                name=name,
                defaults={
                    'start_date': start_date,
                    'end_date': end_date,
                    'is_active': name == Term.Name.TERM_1 and not active_term_exists,
                },
            )
            self.counts.record('Term', created, term)
            result[name] = term
        term_one = result.get(Term.Name.TERM_1)
        if active_term_exists and (term_one is None or not term_one.is_active):
            self.warnings.append(
                'A term is already active for 2027; existing term activity was preserved.'
            )
        if term_one is None:
            self.warnings.append('Term 1 could not be created within the existing academic year date range.')
        return result

    def _get_grades_and_streams(self, school):
        grades = {}
        streams = {}
        for level in range(1, 10):
            grade = Grade.objects.filter(school=school, level_order=level).first()
            created = False
            if grade is None:
                grade = Grade.objects.filter(
                    school=school,
                    name__iexact=f'Grade {level}',
                ).first()
                if grade is None:
                    grade, created = Grade.objects.get_or_create(
                        school=school,
                        name=f'Grade {level}',
                        defaults={
                            'level_order': level,
                            'education_level': (
                                Grade.EducationLevel.PRIMARY
                                if level <= 6
                                else Grade.EducationLevel.JUNIOR_SCHOOL
                            ),
                            'is_active': True,
                        },
                    )
                elif grade.level_order != level:
                    self.warnings.append(
                        f'Reused existing grade {grade.name} for the Grade {level} slot; its level order was not changed.'
                    )
            self.counts.record('Grade', created, grade)
            grades[level] = grade

            for stream_name in ('East', 'West'):
                stream, stream_created = Stream.objects.get_or_create(
                    grade=grade,
                    name=stream_name,
                    defaults={'school': school, 'is_active': True},
                )
                self.counts.record('Stream', stream_created, stream)
                streams[(level, stream_name)] = stream
        return grades, streams

    def _get_subjects_and_assignments(self, school, year, grades):
        primary_subjects = (
            ('English', 'ENG'),
            ('Kiswahili', 'KIS'),
            ('Mathematics', 'MAT'),
            ('Environmental Activities', 'ENV'),
            ('Creative Arts', 'CRA'),
            ('Religious Education', 'REL'),
        )
        upper_primary_subjects = (
            ('English', 'ENG'),
            ('Kiswahili', 'KIS'),
            ('Mathematics', 'MAT'),
            ('Integrated Science', 'SCI'),
            ('Social Studies', 'SOC'),
            ('Creative Arts', 'CRA'),
            ('Agriculture', 'AGR'),
            ('Religious Education', 'REL'),
        )
        junior_subjects = upper_primary_subjects + (
            ('Pre-Technical Studies', 'PTS'),
        )
        teacher = User.objects.filter(
            role=User.Role.TEACHER,
            is_active=True,
        ).order_by('pk').first()

        for level, grade in grades.items():
            education_level = grade.education_level
            if level <= 3:
                subject_specs = primary_subjects
            elif level <= 6:
                subject_specs = upper_primary_subjects
            else:
                subject_specs = junior_subjects

            for subject_name, code in subject_specs:
                subject = Subject.objects.filter(
                    school=school,
                    name__iexact=subject_name,
                    education_level=education_level,
                ).first()
                created = False
                if subject is None:
                    code_root = f'DEMO-{education_level}-{code}'
                    candidate_code = code_root
                    suffix = 2
                    while Subject.objects.filter(school=school, code=candidate_code).exists():
                        candidate_code = f'{code_root}-{suffix}'
                        suffix += 1
                    subject = Subject.objects.create(
                        school=school,
                        code=candidate_code,
                        name=subject_name,
                        description='Configurable fictional KPS-001 demonstration learning area.',
                        education_level=education_level,
                        is_active=True,
                    )
                    created = True
                self.counts.record('Subject', created, subject)

                assignment, assignment_created = ClassSubject.objects.get_or_create(
                    grade=grade,
                    subject=subject,
                    academic_year=year,
                    defaults={'teacher': teacher, 'is_active': True},
                )
                self.counts.record('Class subject', assignment_created, assignment)

    def _get_students(self, school, year, grades, streams):
        desired_admission_date = date(2027, 1, 4)
        demo_admission_date = (
            desired_admission_date
            if year.start_date <= desired_admission_date <= year.end_date
            else year.start_date
        )
        for index in range(1, 19):
            grade_level = ((index - 1) // 2) + 1
            stream_name = 'East' if index % 2 else 'West'
            admission_number = f'KPS-DEMO-2027-{index:03d}'
            date_of_admission = demo_admission_date
            student, created = Student.objects.get_or_create(
                school=school,
                admission_number=admission_number,
                defaults={
                    'first_name': 'Demo',
                    'middle_name': 'Learner',
                    'last_name': f'{index:03d}',
                    'date_of_birth': date(
                        date_of_admission.year - (6 + grade_level - 1),
                        1,
                        1,
                    ),
                    'gender': Student.Gender.FEMALE if index % 2 else Student.Gender.MALE,
                    'date_of_admission': date_of_admission,
                    'previous_school': '',
                    'special_notes': 'Fictional demonstration record; not a real learner.',
                    'is_active': True,
                },
            )
            self.counts.record('Student', created, student)

            _enrolment, enrolment_created = StudentEnrolment.objects.get_or_create(
                student=student,
                academic_year=year,
                status=StudentEnrolment.Status.ACTIVE,
                defaults={
                    'grade': grades[grade_level],
                    'stream': streams[(grade_level, stream_name)],
                    'enrolment_date': max(date_of_admission, year.start_date),
                    'remarks': 'Fictional KPS-001 demonstration enrolment.',
                },
            )
            self.counts.record('Student enrolment', enrolment_created, _enrolment)

            family_number = (index + 1) // 2
            for guardian_number, role in ((1, 'A'), (2, 'B')):
                guardian, guardian_created = Guardian.objects.get_or_create(
                    first_name='Demo',
                    middle_name='Guardian',
                    last_name=f'{role}{family_number:03d}',
                    telephone=f'DEMO-NOT-A-REAL-CONTACT-{role}-{family_number:03d}',
                    defaults={
                        'email': f'guardian.{role.lower()}{family_number:03d}@example.invalid',
                        'address': 'Fictional demonstration address',
                        'occupation': 'Demonstration data',
                    },
                )
                self.counts.record('Guardian', guardian_created, guardian)
                link, link_created = StudentGuardian.objects.get_or_create(
                    student=student,
                    guardian=guardian,
                    defaults={
                        'relationship': 'Parent/guardian',
                        'relationship_description': 'Fictional demonstration contact',
                        'is_primary': guardian_number == 1,
                        'is_emergency_contact': guardian_number == 1,
                    },
                )
                self.counts.record('Student-guardian link', link_created, link)

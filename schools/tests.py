from datetime import date

from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import AcademicYear, ClassSubject, Grade, School, Stream, Subject, Term


class SchoolStructureModelTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(
            name='EDUTrack Demo School',
            code='EDU001',
            physical_address='Town Centre',
            county='Nairobi',
            sub_county='Westlands',
            telephone='0700000000',
        )

    def create_academic_year(self, **kwargs):
        values = {
            'school': self.school,
            'name': '2026',
            'start_date': date(2026, 1, 1),
            'end_date': date(2026, 12, 31),
        }
        values.update(kwargs)
        return AcademicYear.objects.create(**values)

    def test_school_creation(self):
        self.assertEqual(str(self.school), 'EDUTrack Demo School')

    def test_duplicate_school_code_is_rejected(self):
        with self.assertRaises(ValidationError):
            School(
                name='Another School',
                code='EDU001',
                physical_address='Another address',
                county='Nairobi',
                sub_county='Kibra',
                telephone='0711111111',
            ).full_clean()

    def test_academic_year_rejects_reversed_dates(self):
        year = AcademicYear(
            school=self.school,
            name='2027',
            start_date=date(2027, 12, 31),
            end_date=date(2027, 1, 1),
        )
        with self.assertRaises(ValidationError):
            year.full_clean()

    def test_only_one_academic_year_can_be_active_per_school(self):
        self.create_academic_year(is_active=True)
        conflicting_year = AcademicYear(
            school=self.school,
            name='2027',
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
            is_active=True,
        )
        with self.assertRaises(ValidationError):
            conflicting_year.full_clean()

    def test_term_creation_and_date_validation(self):
        year = self.create_academic_year()
        term = Term.objects.create(
            academic_year=year,
            name=Term.Name.TERM_1,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 4, 30),
        )
        self.assertEqual(term.school, self.school)

        invalid_term = Term(
            academic_year=year,
            name=Term.Name.TERM_2,
            start_date=date(2026, 5, 1),
            end_date=date(2026, 4, 30),
        )
        with self.assertRaises(ValidationError):
            invalid_term.full_clean()

    def test_only_one_term_can_be_active_per_year(self):
        year = self.create_academic_year()
        Term.objects.create(
            academic_year=year,
            name=Term.Name.TERM_1,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 4, 30),
            is_active=True,
        )
        conflicting_term = Term(
            academic_year=year,
            name=Term.Name.TERM_2,
            start_date=date(2026, 5, 1),
            end_date=date(2026, 8, 31),
            is_active=True,
        )
        with self.assertRaises(ValidationError):
            conflicting_term.full_clean()

    def test_grade_duplicate_name_and_level_are_rejected(self):
        Grade.objects.create(
            school=self.school,
            name='Grade 1',
            level_order=1,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        duplicate_name = Grade(
            school=self.school,
            name='Grade 1',
            level_order=2,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        duplicate_level = Grade(
            school=self.school,
            name='Grade One',
            level_order=1,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        with self.assertRaises(ValidationError):
            duplicate_name.full_clean()
        with self.assertRaises(ValidationError):
            duplicate_level.full_clean()

    def test_stream_creation_and_duplicate_name_rejection(self):
        grade = Grade.objects.create(
            school=self.school,
            name='Grade 4',
            level_order=4,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        stream = Stream.objects.create(school=self.school, grade=grade, name='East', capacity=35)
        self.assertEqual(str(stream), 'Grade 4 East')
        duplicate = Stream(school=self.school, grade=grade, name='East')
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_subject_creation_and_code_uniqueness(self):
        Subject.objects.create(
            school=self.school,
            name='Mathematics',
            code='MATH',
            education_level=Subject.EducationLevel.PRIMARY,
        )
        duplicate = Subject(
            school=self.school,
            name='Another Mathematics',
            code='MATH',
            education_level=Subject.EducationLevel.PRIMARY,
        )
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_class_subject_assignment_and_duplicate_rejection(self):
        grade = Grade.objects.create(
            school=self.school,
            name='Grade 5',
            level_order=5,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        subject = Subject.objects.create(
            school=self.school,
            name='English',
            code='ENG',
            education_level=Subject.EducationLevel.PRIMARY,
        )
        teacher = User.objects.create_user(username='assignedteacher', password='ValidPass123!')
        assignment = ClassSubject.objects.create(grade=grade, subject=subject, teacher=teacher)
        self.assertEqual(assignment.teacher, teacher)

        duplicate = ClassSubject(grade=grade, subject=subject)
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

        with self.assertRaises(ProtectedError):
            grade.delete()


class SchoolStructurePermissionTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(
            name='Permission Test School',
            code='PERM001',
            physical_address='Address',
            county='Nairobi',
            sub_county='Dagoretti',
            telephone='0700000000',
        )
        self.admin = User.objects.create_user(
            username='structureadmin',
            password='ValidPass123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.headteacher = User.objects.create_user(
            username='structurehead',
            password='ValidPass123!',
            role=User.Role.HEADTEACHER,
        )
        self.teacher = User.objects.create_user(
            username='structureteacher',
            password='ValidPass123!',
            role=User.Role.TEACHER,
        )

    def test_anonymous_user_cannot_view_grades(self):
        response = self.client.get(reverse('schools:structure_list', args=['grades']))
        self.assertEqual(response.status_code, 302)

    def test_headteacher_can_view_but_not_manage_grades(self):
        self.client.login(username='structurehead', password='ValidPass123!')
        listing = self.client.get(reverse('schools:structure_list', args=['grades']))
        creation = self.client.get(reverse('schools:structure_create', args=['grades']))
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(creation.status_code, 403)

    def test_headteacher_can_manage_when_explicitly_authorized(self):
        permission = Permission.objects.get(
            content_type__app_label='schools',
            codename='manage_academic_structure',
        )
        self.headteacher.user_permissions.add(permission)
        self.client.login(username='structurehead', password='ValidPass123!')
        response = self.client.get(reverse('schools:structure_create', args=['grades']))
        self.assertEqual(response.status_code, 200)

    def test_teacher_cannot_create_grade(self):
        self.client.login(username='structureteacher', password='ValidPass123!')
        response = self.client.get(reverse('schools:structure_create', args=['grades']))
        self.assertEqual(response.status_code, 403)

    def test_admin_can_create_academic_structure(self):
        self.client.login(username='structureadmin', password='ValidPass123!')
        response = self.client.get(reverse('schools:structure_create', args=['grades']))
        self.assertEqual(response.status_code, 200)

    def test_admin_activation_replaces_active_academic_year(self):
        first_year = AcademicYear.objects.create(
            school=self.school,
            name='2026',
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            is_active=True,
        )
        next_year = AcademicYear.objects.create(
            school=self.school,
            name='2027',
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
        )
        self.client.login(username='structureadmin', password='ValidPass123!')
        response = self.client.post(
            reverse('schools:structure_toggle', args=['academic-years', next_year.pk])
        )
        first_year.refresh_from_db()
        next_year.refresh_from_db()
        self.assertRedirects(response, reverse('schools:structure_list', args=['academic-years']))
        self.assertFalse(first_year.is_active)
        self.assertTrue(next_year.is_active)

    def test_teacher_only_sees_assigned_subjects(self):
        grade = Grade.objects.create(
            school=self.school,
            name='Grade 6',
            level_order=6,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        assigned_subject = Subject.objects.create(
            school=self.school,
            name='Science',
            code='SCI',
            education_level=Subject.EducationLevel.PRIMARY,
        )
        other_subject = Subject.objects.create(
            school=self.school,
            name='English',
            code='ENG',
            education_level=Subject.EducationLevel.PRIMARY,
        )
        ClassSubject.objects.create(
            grade=grade,
            subject=assigned_subject,
            teacher=self.teacher,
        )
        self.client.login(username='structureteacher', password='ValidPass123!')
        response = self.client.get(reverse('schools:structure_list', args=['subjects']))
        self.assertContains(response, 'Science')
        self.assertNotContains(response, 'English')

    def test_school_profile_and_dashboard_include_configured_school(self):
        self.client.login(username='structurehead', password='ValidPass123!')
        profile = self.client.get(reverse('schools:school_profile'))
        dashboard = self.client.get(reverse('dashboard'))
        self.assertContains(profile, self.school.name)
        self.assertContains(dashboard, self.school.name)

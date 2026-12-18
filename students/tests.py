from datetime import date
from io import BytesIO, StringIO
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from accounts.models import User
from schools.models import AcademicYear, Grade, School, Stream

from .forms import StudentUpdateForm
from .models import Guardian, Student, StudentEnrolment, StudentGuardian
from .services import change_student_placement


class StudentFixtureMixin:
    def setUp(self):
        self.school = School.objects.create(
            name='Student Test School',
            code='STUDENT-TEST',
            physical_address='',
            county='',
            sub_county='',
            telephone='',
        )
        self.year = AcademicYear.objects.create(
            school=self.school,
            name='2027',
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
            is_active=True,
        )
        self.grade_one = Grade.objects.create(
            school=self.school,
            name='Grade 1',
            level_order=1,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        self.grade_two = Grade.objects.create(
            school=self.school,
            name='Grade 2',
            level_order=2,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        self.east = Stream.objects.create(school=self.school, grade=self.grade_one, name='East')
        self.west = Stream.objects.create(school=self.school, grade=self.grade_one, name='West')
        self.grade_two_east = Stream.objects.create(
            school=self.school,
            grade=self.grade_two,
            name='East',
        )
        self.student = self.create_student('ADM-001')

    def create_student(self, admission_number, **kwargs):
        values = {
            'school': self.school,
            'admission_number': admission_number,
            'first_name': 'Demo',
            'middle_name': 'Test',
            'last_name': 'Learner',
            'date_of_birth': date(2015, 5, 12),
            'gender': Student.Gender.FEMALE,
            'date_of_admission': date(2027, 1, 4),
        }
        values.update(kwargs)
        return Student.objects.create(**values)

    def create_enrolment(self, student=None, **kwargs):
        values = {
            'student': student or self.student,
            'academic_year': self.year,
            'grade': self.grade_one,
            'stream': self.east,
            'enrolment_date': date(2027, 1, 4),
            'status': StudentEnrolment.Status.ACTIVE,
        }
        values.update(kwargs)
        return StudentEnrolment.objects.create(**values)


class StudentModelTests(StudentFixtureMixin, TestCase):
    def test_student_registration_and_name(self):
        self.assertEqual(self.student.full_name, 'Demo Test Learner')
        self.assertEqual(str(self.student), 'Demo Test Learner (ADM-001)')

    def test_admission_number_is_unique_per_school(self):
        duplicate = Student(
            school=self.school,
            admission_number='ADM-001',
            first_name='Another',
            last_name='Learner',
            date_of_birth=date(2014, 1, 1),
            gender=Student.Gender.MALE,
            date_of_admission=date(2027, 1, 4),
        )
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_birth_date_cannot_be_after_admission(self):
        invalid = Student(
            school=self.school,
            admission_number='ADM-002',
            first_name='Future',
            last_name='Learner',
            date_of_birth=date(2027, 1, 5),
            gender=Student.Gender.FEMALE,
            date_of_admission=date(2027, 1, 4),
        )
        with self.assertRaises(ValidationError):
            invalid.full_clean()

    def test_profile_photo_rejects_non_image_upload(self):
        form = StudentUpdateForm(
            data={
                'admission_number': self.student.admission_number,
                'first_name': self.student.first_name,
                'middle_name': self.student.middle_name,
                'last_name': self.student.last_name,
                'date_of_birth': self.student.date_of_birth,
                'gender': self.student.gender,
                'date_of_admission': self.student.date_of_admission,
                'previous_school': '',
                'special_notes': '',
                'is_active': 'on',
            },
            files={
                'profile_photo': SimpleUploadedFile(
                    'fake.png',
                    b'not an image',
                    content_type='image/png',
                ),
            },
            instance=self.student,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('profile_photo', form.errors)

    def test_guardians_link_many_to_many_with_primary_and_emergency_flags(self):
        guardian = Guardian.objects.create(
            first_name='Demo',
            last_name='Guardian',
            telephone='NOT-A-REAL-PHONE',
        )
        other_student = self.create_student('ADM-002', first_name='Second')
        StudentGuardian.objects.create(
            student=self.student,
            guardian=guardian,
            relationship='Parent',
            is_primary=True,
            is_emergency_contact=True,
        )
        StudentGuardian.objects.create(
            student=other_student,
            guardian=guardian,
            relationship='Parent',
        )
        second_guardian = Guardian.objects.create(
            first_name='Another',
            last_name='Guardian',
            telephone='NOT-A-REAL-PHONE-2',
        )
        StudentGuardian.objects.create(
            student=self.student,
            guardian=second_guardian,
            relationship='Guardian',
        )
        self.assertEqual(self.student.guardian_links.count(), 2)
        self.assertEqual(guardian.student_links.count(), 2)

    def test_active_enrolment_validation_and_duplicate_prevention(self):
        enrolment = self.create_enrolment()
        self.assertEqual(enrolment.student, self.student)
        duplicate = StudentEnrolment(
            student=self.student,
            academic_year=self.year,
            grade=self.grade_one,
            stream=self.west,
            enrolment_date=date(2027, 2, 1),
            status=StudentEnrolment.Status.ACTIVE,
        )
        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_enrolment_rejects_mismatched_grade_and_stream(self):
        invalid = StudentEnrolment(
            student=self.student,
            academic_year=self.year,
            grade=self.grade_two,
            stream=self.east,
            enrolment_date=date(2027, 1, 4),
        )
        with self.assertRaises(ValidationError):
            invalid.full_clean()

    def test_enrolment_rejects_cross_school_year(self):
        other_school = School.objects.create(
            name='Other Test School',
            code='STUDENT-OTHER',
            physical_address='',
            county='',
            sub_county='',
            telephone='',
        )
        other_year = AcademicYear.objects.create(
            school=other_school,
            name='2027',
            start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31),
        )
        invalid = StudentEnrolment(
            student=self.student,
            academic_year=other_year,
            grade=self.grade_one,
            stream=self.east,
            enrolment_date=date(2027, 1, 4),
        )
        with self.assertRaises(ValidationError):
            invalid.full_clean()

    def test_placement_change_preserves_transfer_history(self):
        old_enrolment = self.create_enrolment()
        staff = User.objects.create_user(
            username='placementadmin',
            password='Pass123!safe',
            role=User.Role.ADMIN,
        )
        new_enrolment, movement = change_student_placement(
            student=self.student,
            academic_year=self.year,
            grade=self.grade_one,
            stream=self.west,
            effective_date=date(2027, 5, 1),
            reason='Fictional stream transfer',
            performed_by=staff,
        )
        old_enrolment.refresh_from_db()
        self.assertEqual(old_enrolment.status, StudentEnrolment.Status.TRANSFERRED)
        self.assertEqual(new_enrolment.status, StudentEnrolment.Status.ACTIVE)
        self.assertEqual(movement.previous_stream, self.east)
        self.assertEqual(movement.new_stream, self.west)
        self.assertEqual(self.student.movements.count(), 1)

    def test_promotion_to_new_year_preserves_previous_enrolment(self):
        old_enrolment = self.create_enrolment()
        next_year = AcademicYear.objects.create(
            school=self.school,
            name='2028',
            start_date=date(2028, 1, 1),
            end_date=date(2028, 12, 31),
        )
        _new_enrolment, movement = change_student_placement(
            student=self.student,
            academic_year=next_year,
            grade=self.grade_two,
            stream=self.grade_two_east,
            effective_date=date(2028, 1, 3),
            reason='Promotion to next grade',
            performed_by=None,
        )
        old_enrolment.refresh_from_db()
        self.assertEqual(old_enrolment.status, StudentEnrolment.Status.COMPLETED)
        self.assertEqual(movement.previous_grade, self.grade_one)
        self.assertEqual(movement.new_grade, self.grade_two)


class StudentViewTests(StudentFixtureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_user(
            username='studentadmin',
            password='Pass123!safe',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.headteacher = User.objects.create_user(
            username='studenthead',
            password='Pass123!safe',
            role=User.Role.HEADTEACHER,
        )
        self.teacher = User.objects.create_user(
            username='studentteacher',
            password='Pass123!safe',
            role=User.Role.TEACHER,
        )
        self.exam_officer = User.objects.create_user(
            username='studentexam',
            password='Pass123!safe',
            role=User.Role.EXAM_OFFICER,
        )
    def test_student_list_search_and_filters(self):
        self.create_enrolment()
        self.client.force_login(self.admin)
        response = self.client.get(reverse('students:student_list'), {
            'search': 'ADM-001',
            'grade': self.grade_one.pk,
            'stream': self.east.pk,
            'academic_year': self.year.pk,
            'status': 'active',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Demo Test Learner')
        self.assertEqual(response.context['total_students'], 1)
        self.assertEqual(response.context['active_year_students'], 1)

    def test_teacher_sees_only_assigned_student_and_no_guardian_fields(self):
        self.create_enrolment()
        self.east.class_teacher = self.teacher
        self.east.save(update_fields=('class_teacher',))
        other_student = self.create_student('ADM-OTHER', first_name='Private')
        other_grade = Grade.objects.create(
            school=self.school,
            name='Grade 3',
            level_order=3,
            education_level=Grade.EducationLevel.PRIMARY,
        )
        other_stream = Stream.objects.create(
            school=self.school,
            grade=other_grade,
            name='East',
        )
        self.create_enrolment(
            student=other_student,
            grade=other_grade,
            stream=other_stream,
        )
        guardian = Guardian.objects.create(
            first_name='Private',
            last_name='Guardian',
            telephone='PRIVATE-NUMBER',
        )
        StudentGuardian.objects.create(
            student=self.student,
            guardian=guardian,
            relationship='Parent',
        )
        self.client.force_login(self.teacher)
        listing = self.client.get(reverse('students:student_list'))
        profile = self.client.get(reverse('students:student_profile', args=[self.student.pk]))
        hidden_profile = self.client.get(reverse('students:student_profile', args=[other_student.pk]))
        self.assertContains(listing, 'ADM-001')
        self.assertNotContains(listing, 'ADM-OTHER')
        self.assertNotContains(profile, 'PRIVATE-NUMBER')
        self.assertEqual(hidden_profile.status_code, 404)

    def test_exam_officer_cannot_view_guardian_details_or_notes(self):
        self.student.special_notes = 'Sensitive medical note'
        self.student.save(update_fields=('special_notes',))
        guardian = Guardian.objects.create(
            first_name='Hidden',
            last_name='Guardian',
            telephone='HIDDEN-CONTACT',
        )
        StudentGuardian.objects.create(
            student=self.student,
            guardian=guardian,
            relationship='Parent',
        )
        self.client.force_login(self.exam_officer)
        response = self.client.get(reverse('students:student_profile', args=[self.student.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Hidden Guardian')
        self.assertNotContains(response, 'HIDDEN-CONTACT')
        self.assertNotContains(response, 'Sensitive medical note')

    def test_headteacher_can_register_but_teacher_cannot(self):
        self.client.force_login(self.headteacher)
        self.assertEqual(
            self.client.get(reverse('students:student_create')).status_code,
            200,
        )
        self.client.force_login(self.teacher)
        self.assertEqual(
            self.client.get(reverse('students:student_create')).status_code,
            403,
        )

    def test_registration_creates_student_enrolment_and_multiple_guardians(self):
        self.client.force_login(self.admin)
        data = {
            'school': self.school.pk,
            'admission_number': 'WEB-001',
            'first_name': 'Web',
            'middle_name': '',
            'last_name': 'Student',
            'date_of_birth': '2015-03-04',
            'gender': Student.Gender.FEMALE,
            'date_of_admission': '2027-01-04',
            'previous_school': '',
            'special_notes': 'Fictional test data',
            'academic_year': self.year.pk,
            'grade': self.grade_one.pk,
            'stream': self.east.pk,
            'guardians-TOTAL_FORMS': '2',
            'guardians-INITIAL_FORMS': '0',
            'guardians-MIN_NUM_FORMS': '0',
            'guardians-MAX_NUM_FORMS': '1000',
            'guardians-0-first_name': 'First',
            'guardians-0-middle_name': '',
            'guardians-0-last_name': 'Guardian',
            'guardians-0-relationship': 'Parent',
            'guardians-0-relationship_description': '',
            'guardians-0-telephone': 'NOT-A-REAL-PHONE-1',
            'guardians-0-alternative_telephone': '',
            'guardians-0-email': '',
            'guardians-0-address': '',
            'guardians-0-occupation': '',
            'guardians-0-is_primary': 'on',
            'guardians-0-is_emergency_contact': 'on',
            'guardians-1-first_name': 'Second',
            'guardians-1-middle_name': '',
            'guardians-1-last_name': 'Guardian',
            'guardians-1-relationship': 'Guardian',
            'guardians-1-relationship_description': '',
            'guardians-1-telephone': 'NOT-A-REAL-PHONE-2',
            'guardians-1-alternative_telephone': '',
            'guardians-1-email': '',
            'guardians-1-address': '',
            'guardians-1-occupation': '',
        }
        response = self.client.post(reverse('students:student_create'), data)
        self.assertEqual(response.status_code, 302)
        student = Student.objects.get(admission_number='WEB-001')
        self.assertEqual(student.guardian_links.count(), 2)
        self.assertEqual(student.enrolments.count(), 1)

    def test_unauthenticated_student_list_requires_login(self):
        response = self.client.get(reverse('students:student_list'))
        self.assertEqual(response.status_code, 302)

    def test_teacher_cannot_edit_or_deactivate_student(self):
        self.create_enrolment()
        self.east.class_teacher = self.teacher
        self.east.save(update_fields=('class_teacher',))
        self.client.force_login(self.teacher)
        edit_response = self.client.get(reverse('students:student_edit', args=[self.student.pk]))
        status_response = self.client.post(reverse('students:student_toggle_status', args=[self.student.pk]))
        self.assertEqual(edit_response.status_code, 403)
        self.assertEqual(status_response.status_code, 403)

    def test_student_photo_is_private_and_requires_student_access(self):
        self.create_enrolment()
        self.east.class_teacher = self.teacher
        self.east.save(update_fields=('class_teacher',))
        image_buffer = BytesIO()
        Image.new('RGB', (2, 2), color='blue').save(image_buffer, format='PNG')
        self.student.profile_photo.save(
            'learner.png',
            SimpleUploadedFile(
                'learner.png',
                image_buffer.getvalue(),
                content_type='image/png',
            ),
        )
        self.addCleanup(self.student.profile_photo.delete, save=False)
        private_root = Path(settings.STUDENT_PRIVATE_MEDIA_ROOT).resolve()
        self.assertIn(private_root, Path(self.student.profile_photo.path).resolve().parents)

        self.client.force_login(self.teacher)
        photo_url = reverse('students:student_photo', args=[self.student.pk])
        response = self.client.get(photo_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        response.close()

        self.client.logout()
        self.assertEqual(self.client.get(photo_url).status_code, 302)
        self.assertEqual(self.client.get(self.student.profile_photo.url).status_code, 404)


class DemoSeedCommandTests(TestCase):
    def test_seed_command_is_idempotent_and_preserves_existing_school(self):
        other_school = School.objects.create(
            name='Existing Kapsambo',
            code='EXISTING-2026',
            registration_number='KEEP-THIS',
            physical_address='Existing address',
            county='Existing county',
            sub_county='Existing sub-county',
            telephone='Existing telephone',
        )
        initial_output = StringIO()
        call_command('seed_demo_data', stdout=initial_output)
        demo_school = School.objects.get(code='KPS-001')
        self.assertEqual(demo_school.name, 'KAPSAMBO SCHOOL')
        self.assertEqual(demo_school.county, '')
        self.assertEqual(demo_school.telephone, '')
        self.assertEqual(other_school.name, 'Existing Kapsambo')
        other_school.refresh_from_db()
        self.assertEqual(other_school.physical_address, 'Existing address')
        self.assertEqual(demo_school.students.count(), 18)
        self.assertEqual(demo_school.grades.count(), 9)
        self.assertEqual(demo_school.streams.count(), 18)
        self.assertEqual(demo_school.academic_years.get(name='2027').terms.count(), 3)
        demo_year = demo_school.academic_years.get(name='2027')
        self.assertTrue(demo_year.is_active)
        self.assertEqual(
            list(demo_year.terms.filter(is_active=True).values_list('name', flat=True)),
            ['TERM_1'],
        )
        self.assertEqual(User.objects.count(), 0)
        self.assertIn('created', initial_output.getvalue())

        before_counts = (
            demo_school.students.count(),
            demo_school.grades.count(),
            demo_school.streams.count(),
            demo_school.subjects.count(),
        )
        second_output = StringIO()
        call_command('seed_demo_data', stdout=second_output)
        demo_school.refresh_from_db()
        after_counts = (
            demo_school.students.count(),
            demo_school.grades.count(),
            demo_school.streams.count(),
            demo_school.subjects.count(),
        )
        self.assertEqual(before_counts, after_counts)
        self.assertIn('reused', second_output.getvalue())

    def test_existing_kps_profile_is_reused_without_overwriting(self):
        school = School.objects.create(
            name='Existing KPS Configuration',
            code='KPS-001',
            registration_number='KEEP-REG',
            physical_address='Keep address',
            county='Keep county',
            sub_county='Keep sub-county',
            telephone='Keep telephone',
        )
        output = StringIO()
        call_command('seed_demo_data', stdout=output)
        school.refresh_from_db()
        self.assertEqual(school.name, 'Existing KPS Configuration')
        self.assertEqual(school.registration_number, 'KEEP-REG')
        self.assertEqual(school.county, 'Keep county')
        self.assertIn('already exists', output.getvalue())

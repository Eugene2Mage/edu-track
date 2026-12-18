from django.test import TestCase

from .models import User


class UserModelTests(TestCase):
    def test_normal_user_defaults_to_teacher(self):
        user = User.objects.create_user(
            username='teacher',
            email='teacher@example.com',
            password='TestPass123!',
        )

        self.assertEqual(user.role, User.Role.TEACHER)

    def test_superuser_defaults_to_admin(self):
        user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='TestPass123!',
        )

        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertEqual(user.role, User.Role.ADMIN)

    def test_supported_roles_exist(self):
        self.assertEqual(
            {value for value, _label in User.Role.choices},
            {'ADMIN', 'HEADTEACHER', 'TEACHER', 'EXAM_OFFICER'},
        )


class AuthenticationAndAccessTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='phase2admin',
            password='TestPass123!',
            role=User.Role.ADMIN,
            is_staff=True,
        )
        self.teacher = User.objects.create_user(
            username='phase2teacher',
            password='TestPass123!',
            role=User.Role.TEACHER,
        )

    def test_login_page_redirects_authenticated_user(self):
        self.client.login(username='phase2admin', password='TestPass123!')
        response = self.client.get('/login/')
        self.assertRedirects(response, '/dashboard/')

    def test_dashboard_requires_login(self):
        response = self.client.get('/dashboard/')
        self.assertRedirects(response, '/login/?next=/dashboard/')

    def test_dashboard_access_for_authenticated_roles(self):
        self.client.login(username='phase2teacher', password='TestPass123!')
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 200)

    def test_user_management_requires_admin(self):
        self.client.login(username='phase2teacher', password='TestPass123!')
        response = self.client.get('/users/')
        self.assertEqual(response.status_code, 403)

    def test_admin_can_open_user_management(self):
        self.client.login(username='phase2admin', password='TestPass123!')
        response = self.client.get('/users/')
        self.assertEqual(response.status_code, 200)

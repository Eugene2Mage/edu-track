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

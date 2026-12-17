from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, username, email=None, password=None, **extra_fields):
        if not username:
            raise ValueError('The username must be set.')

        email = self.normalize_email(email)
        extra_fields.setdefault('role', User.Role.TEACHER)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', User.Role.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Administrator'
        HEADTEACHER = 'HEADTEACHER', 'Headteacher'
        TEACHER = 'TEACHER', 'Teacher'
        EXAM_OFFICER = 'EXAM_OFFICER', 'Examination Officer'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TEACHER,
    )
    phone_number = models.CharField(max_length=20, blank=True)

    objects = UserManager()

    def __str__(self):
        full_name = self.get_full_name()
        return full_name if full_name else self.username

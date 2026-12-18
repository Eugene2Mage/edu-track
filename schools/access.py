from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from accounts.models import User


def can_manage_academic_structure(user):
    return bool(
        user.is_authenticated
        and (
            user.is_superuser
            or user.role == User.Role.ADMIN
            or (
                user.role == User.Role.HEADTEACHER
                and user.has_perm('schools.manage_academic_structure')
            )
        )
    )


def academic_structure_manager_required(view_func):
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not can_manage_academic_structure(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return wrapped

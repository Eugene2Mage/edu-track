from accounts.access import role_required
from accounts.models import User


student_view_required = role_required(
    User.Role.ADMIN,
    User.Role.HEADTEACHER,
    User.Role.TEACHER,
    User.Role.EXAM_OFFICER,
)
student_manager_required = role_required(User.Role.ADMIN, User.Role.HEADTEACHER)

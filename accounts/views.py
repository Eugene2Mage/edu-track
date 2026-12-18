from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import AdminPasswordChangeForm
from django.contrib.auth.views import (
    LoginView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.db.models import Q
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods

from .access import role_required
from .forms import UserCreateForm, UserEditForm
from .models import User
from schools.models import AcademicYear, Grade, School, Stream, Subject, Term


class CustomLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True


class CustomPasswordChangeView(PasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('password_change_done')

    def form_valid(self, form):
        response = super().form_valid(form)
        update_session_auth_hash(self.request, form.user)
        messages.success(self.request, 'Your password was changed successfully.')
        return response


class PasswordChangeDoneView(PasswordChangeDoneView):
    template_name = 'accounts/password_change_done.html'


def dashboard_redirect(request):
    return redirect('dashboard' if request.user.is_authenticated else 'login')


@require_http_methods(['GET'])
@role_required(
    User.Role.ADMIN,
    User.Role.HEADTEACHER,
    User.Role.TEACHER,
    User.Role.EXAM_OFFICER,
)
def dashboard(request):
    school = School.objects.filter(is_active=True).first()
    context = {
        'active_user_count': User.objects.filter(is_active=True).count(),
        'registered_user_count': User.objects.count(),
        'school': school,
        'active_academic_year': AcademicYear.objects.filter(
            school=school, is_active=True
        ).first() if school else None,
        'active_term': Term.objects.filter(
            academic_year__school=school, academic_year__is_active=True, is_active=True
        ).first() if school else None,
        'grade_count': Grade.objects.filter(school=school, is_active=True).count() if school else 0,
        'stream_count': Stream.objects.filter(school=school, is_active=True).count() if school else 0,
        'subject_count': Subject.objects.filter(school=school, is_active=True).count() if school else 0,
    }
    return render(request, 'accounts/dashboard.html', context)


@role_required(User.Role.ADMIN)
def user_list(request):
    users = User.objects.all().order_by('username')
    search = request.GET.get('search', '').strip()
    role = request.GET.get('role', '').strip()
    status = request.GET.get('status', '').strip()

    if search:
        users = users.filter(
            Q(username__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
        )
    if role:
        users = users.filter(role=role)
    if status == 'active':
        users = users.filter(is_active=True)
    elif status == 'inactive':
        users = users.filter(is_active=False)

    return render(request, 'accounts/user_list.html', {
        'users': users,
        'roles': User.Role.choices,
        'search': search,
        'selected_role': role,
        'selected_status': status,
    })


@role_required(User.Role.ADMIN)
@require_http_methods(['GET', 'POST'])
def user_create(request):
    form = UserCreateForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        messages.success(request, f'User {user.username} was created successfully.')
        return redirect('user_list')
    return render(request, 'accounts/user_form.html', {
        'form': form,
        'page_title': 'Create user',
        'submit_label': 'Create user',
    })


@role_required(User.Role.ADMIN)
@require_http_methods(['GET', 'POST'])
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = UserEditForm(request.POST or None, instance=user)

    if request.method == 'POST' and form.is_valid():
        if user.pk == request.user.pk:
            cleaned = form.cleaned_data
            if not cleaned['is_active']:
                form.add_error('is_active', 'You cannot deactivate your own account.')
            elif cleaned['role'] != User.Role.ADMIN:
                form.add_error('role', 'You cannot remove your own administrator role.')

        if not form.errors:
            form.save()
            messages.success(request, f'User {user.username} was updated successfully.')
            return redirect('user_list')

    return render(request, 'accounts/user_form.html', {
        'form': form,
        'page_title': f'Edit {user.username}',
        'submit_label': 'Save changes',
        'editing_user': user,
    })


@role_required(User.Role.ADMIN)
@require_http_methods(['GET', 'POST'])
def user_password_reset(request, pk):
    user = get_object_or_404(User, pk=pk)
    form = AdminPasswordChangeForm(user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Password reset successfully for {user.username}.')
        return redirect('user_list')
    return render(request, 'accounts/password_reset.html', {
        'form': form,
        'target_user': user,
    })


@require_http_methods(['GET'])
def coming_soon(request, module_name):
    if not request.user.is_authenticated:
        return redirect('login')
    if module_name == 'settings' and not (
        request.user.is_superuser or request.user.role == User.Role.ADMIN
    ):
        raise PermissionDenied

    labels = {
        'students': 'Students',
        'teachers': 'Teachers',
        'classes': 'Classes',
        'subjects': 'Subjects',
        'examinations': 'Examinations',
        'results': 'Results',
        'report-cards': 'Report Cards',
        'attendance': 'Attendance',
        'settings': 'Settings',
    }
    return render(request, 'accounts/coming_soon.html', {
        'module_label': labels.get(module_name, 'Module'),
    })

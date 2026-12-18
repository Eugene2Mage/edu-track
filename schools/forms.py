from django import forms

from accounts.models import User

from .models import AcademicYear, ClassSubject, Grade, School, Stream, Subject, Term


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            else:
                field.widget.attrs['class'] = 'form-control'


class SchoolForm(StyledModelForm):
    class Meta:
        model = School
        fields = (
            'name', 'code', 'registration_number', 'logo', 'physical_address',
            'county', 'sub_county', 'telephone', 'email', 'postal_address', 'is_active',
        )


class AcademicYearForm(StyledModelForm):
    class Meta:
        model = AcademicYear
        fields = ('school', 'name', 'start_date', 'end_date', 'is_active')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }


class TermForm(StyledModelForm):
    class Meta:
        model = Term
        fields = ('academic_year', 'name', 'start_date', 'end_date', 'is_active')
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }


class GradeForm(StyledModelForm):
    class Meta:
        model = Grade
        fields = ('school', 'name', 'level_order', 'education_level', 'is_active')


class StreamForm(StyledModelForm):
    class Meta:
        model = Stream
        fields = ('school', 'grade', 'name', 'class_teacher', 'capacity', 'is_active')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['class_teacher'].queryset = User.objects.filter(
            role=User.Role.TEACHER,
            is_active=True,
        )


class SubjectForm(StyledModelForm):
    class Meta:
        model = Subject
        fields = ('school', 'name', 'code', 'description', 'education_level', 'is_active')


class ClassSubjectForm(StyledModelForm):
    class Meta:
        model = ClassSubject
        fields = ('grade', 'subject', 'teacher', 'academic_year', 'is_active')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['teacher'].queryset = User.objects.filter(
            role=User.Role.TEACHER,
            is_active=True,
        )

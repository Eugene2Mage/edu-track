from django import forms
from django.core.exceptions import ValidationError
from django.forms import BaseFormSet, formset_factory

from schools.models import AcademicYear, Grade, School, Stream

from .models import Student, StudentMovement


class StudentRegistrationForm(forms.ModelForm):
    school = forms.ModelChoiceField(queryset=School.objects.filter(is_active=True))
    academic_year = forms.ModelChoiceField(queryset=AcademicYear.objects.none())
    grade = forms.ModelChoiceField(queryset=Grade.objects.none())
    stream = forms.ModelChoiceField(queryset=Stream.objects.none())

    class Meta:
        model = Student
        fields = (
            'school',
            'admission_number',
            'first_name',
            'middle_name',
            'last_name',
            'date_of_birth',
            'gender',
            'date_of_admission',
            'profile_photo',
            'previous_school',
            'special_notes',
        )
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'date_of_admission': forms.DateInput(attrs={'type': 'date'}),
            'profile_photo': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
            'special_notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['academic_year'].queryset = AcademicYear.objects.filter(
            school__is_active=True,
            is_active=True,
        )
        self.fields['grade'].queryset = Grade.objects.filter(
            school__is_active=True,
            is_active=True,
        )
        self.fields['stream'].queryset = Stream.objects.filter(
            school__is_active=True,
            grade__is_active=True,
            is_active=True,
        )

        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-select' if isinstance(field.widget, forms.Select) else 'form-control')
        for name in ('date_of_birth', 'date_of_admission', 'profile_photo'):
            self.fields[name].widget.attrs['class'] = 'form-control'

    def clean(self):
        cleaned_data = super().clean()
        school = cleaned_data.get('school')
        year = cleaned_data.get('academic_year')
        grade = cleaned_data.get('grade')
        stream = cleaned_data.get('stream')
        if school and year and year.school_id != school.pk:
            self.add_error('academic_year', 'Choose an academic year belonging to the selected school.')
        if school and grade and grade.school_id != school.pk:
            self.add_error('grade', 'Choose a grade belonging to the selected school.')
        if grade and stream and stream.grade_id != grade.pk:
            self.add_error('stream', 'Choose a stream belonging to the selected grade.')
        if year and cleaned_data.get('date_of_admission'):
            effective_enrolment_date = max(
                cleaned_data['date_of_admission'],
                year.start_date,
            )
            if effective_enrolment_date > year.end_date:
                self.add_error(
                    'date_of_admission',
                    'The admission date is after the selected academic year ends.',
                )
        return cleaned_data


class StudentUpdateForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = (
            'admission_number',
            'first_name',
            'middle_name',
            'last_name',
            'date_of_birth',
            'gender',
            'date_of_admission',
            'profile_photo',
            'previous_school',
            'special_notes',
            'is_active',
        )
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'date_of_admission': forms.DateInput(attrs={'type': 'date'}),
            'profile_photo': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
            'special_notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')
        self.fields['is_active'].widget.attrs['class'] = 'form-check-input'


class GuardianDetailsForm(forms.Form):
    first_name = forms.CharField(max_length=80, label='First name')
    middle_name = forms.CharField(max_length=80, required=False, label='Middle name')
    last_name = forms.CharField(max_length=80, label='Last name')
    relationship = forms.CharField(max_length=80, label='Relationship to student')
    relationship_description = forms.CharField(max_length=160, required=False, label='Relationship details')
    telephone = forms.CharField(max_length=40, label='Telephone')
    alternative_telephone = forms.CharField(max_length=40, required=False)
    email = forms.EmailField(required=False)
    address = forms.CharField(max_length=255, required=False)
    occupation = forms.CharField(max_length=120, required=False)
    is_primary = forms.BooleanField(required=False)
    is_emergency_contact = forms.BooleanField(required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'


class GuardianFormSetBase(BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        nonempty_forms = [form for form in self.forms if form.cleaned_data]
        if not nonempty_forms:
            raise ValidationError('Enter at least one guardian.')
        if sum(bool(form.cleaned_data.get('is_primary')) for form in nonempty_forms) > 1:
            raise ValidationError('Select no more than one primary guardian.')
        if sum(bool(form.cleaned_data.get('is_emergency_contact')) for form in nonempty_forms) > 1:
            raise ValidationError('Select no more than one emergency contact.')
        if not any(form.cleaned_data.get('is_primary') for form in nonempty_forms):
            nonempty_forms[0].cleaned_data['is_primary'] = True


GuardianFormSet = formset_factory(
    GuardianDetailsForm,
    formset=GuardianFormSetBase,
    extra=2,
)


class StudentMovementForm(forms.ModelForm):
    grade = forms.ModelChoiceField(queryset=Grade.objects.none(), label='New grade')
    stream = forms.ModelChoiceField(queryset=Stream.objects.none(), label='New stream')
    reason = forms.CharField(max_length=255, widget=forms.Textarea(attrs={'rows': 3}))

    class Meta:
        model = StudentMovement
        fields = ('academic_year', 'effective_date')
        widgets = {'effective_date': forms.DateInput(attrs={'type': 'date'})}

    def __init__(self, *args, **kwargs):
        student = kwargs.pop('student')
        super().__init__(*args, **kwargs)
        school_id = student.school_id
        self.fields['academic_year'].queryset = AcademicYear.objects.filter(
            school_id=school_id,
            is_active=True,
        )
        self.fields['grade'].queryset = Grade.objects.filter(school_id=school_id, is_active=True)
        self.fields['stream'].queryset = Stream.objects.filter(
            grade__school_id=school_id,
            grade__is_active=True,
            is_active=True,
        )
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-select' if isinstance(field.widget, forms.Select) else 'form-control')

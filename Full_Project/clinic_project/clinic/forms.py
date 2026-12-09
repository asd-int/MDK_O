from datetime import date, datetime, timedelta
from django import forms
from .models import Appointment, Diagnosis, Doctor, Patient


class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = ['full_name', 'birth_date', 'policy', 'phone']
        labels = {
            'full_name': 'ФИО пациента',
            'birth_date': 'Дата рождения',
            'policy': 'Номер полиса ОМС',
            'phone': 'Телефон',
        }
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Иванов Иван Иванович'}),
            # формат нужен, чтобы поле даты правильно подставлялось при редактировании
            'birth_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'class': 'form-control', 'type': 'date'}
            ),
            'policy': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '16 цифр полиса'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+7 (999) 000-00-00'}),
        }

    # не даём указать дату рождения в будущем
    def clean_birth_date(self):
        birth_date = self.cleaned_data.get('birth_date')
        if birth_date and birth_date > date.today():
            raise forms.ValidationError('Дата рождения не может быть в будущем.')
        return birth_date

    # обрезаем пробелы и проверяем длину полиса
    def clean_policy(self):
        policy = self.cleaned_data.get('policy', '').strip()
        if len(policy) < 5:
            raise forms.ValidationError('Номер полиса должен содержать минимум 5 символов.')
        return policy


# обычная форма для фильтрации приёмов через GET-параметры
class AppointmentFilterForm(forms.Form):
    q = forms.CharField(
        label='Поиск по пациенту',
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'ФИО пациента...'})
    )
    doctor = forms.ModelChoiceField(
        label='Врач',
        queryset=Doctor.objects.all(),
        required=False,
        empty_label='Все врачи',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    date_from = forms.DateField(
        label='Дата с',
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    date_to = forms.DateField(
        label='Дата по',
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )


class AppointmentForm(forms.ModelForm):
    # дополнительные поля, чтобы можно было сразу добавить новый диагноз
    new_diagnosis_code = forms.CharField(
        label='Код МКБ нового диагноза',
        max_length=10,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Например: J00',
        }),
    )
    new_diagnosis_name = forms.CharField(
        label='Название нового диагноза',
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Например: Острый назофарингит',
        }),
    )

    class Meta:
        model = Appointment
        fields = ['doctor', 'patient', 'appt_date', 'appt_time', 'duration', 'diagnoses', 'prescriptions']
        labels = {
            'doctor': 'Врач',
            'patient': 'Пациент',
            'appt_date': 'Дата приёма',
            'appt_time': 'Время приёма',
            'duration': 'Длительность (мин)',
            'diagnoses': 'Диагнозы',
            'prescriptions': 'Назначения',
        }
        widgets = {
            'doctor': forms.Select(attrs={'class': 'form-select'}),
            'patient': forms.Select(attrs={'class': 'form-select'}),
            # форматы нужны, чтобы поля даты и времени подставлялись при редактировании
            'appt_date': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'class': 'form-control', 'type': 'date'}
            ),
            'appt_time': forms.TimeInput(
                format='%H:%M',
                attrs={'class': 'form-control', 'type': 'time'}
            ),
            'duration': forms.NumberInput(attrs={'class': 'form-control', 'min': 5, 'max': 480}),
            'diagnoses': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
            'prescriptions': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

    # проверяем длительность приёма (от 5 минут до 8 часов)
    def clean_duration(self):
        duration = self.cleaned_data.get('duration')
        if duration is None or not (5 <= duration <= 480):
            raise forms.ValidationError('Длительность приёма должна быть от 5 до 480 минут.')
        return duration

    # проверяем, что выбранное время у врача свободно и не накладывается на другой приём
    def _check_time_overlap(self, doctor, appt_date, appt_time, duration):
        new_start = datetime.combine(appt_date, appt_time)
        new_end = new_start + timedelta(minutes=duration)

        existing_appointments = Appointment.objects.filter(
            doctor=doctor,
            appt_date=appt_date,
        )
        for existing in existing_appointments:
            # при редактировании пропускаем сам этот приём, чтобы не мешал сам себе
            if existing.pk == self.instance.pk:
                continue
            existing_start = datetime.combine(existing.appt_date, existing.appt_time)
            existing_end = existing_start + timedelta(minutes=existing.duration)
            # два приёма пересекаются, если один начинается до окончания другого
            if existing_start < new_end and new_start < existing_end:
                raise forms.ValidationError(
                    'Это время у выбранного врача уже занято другим приёмом.'
                )

    # проверяем поля нового диагноза: должны быть заполнены оба и без повтора кода МКБ
    def _check_new_diagnosis(self, cleaned_data):
        raw_code = cleaned_data.get('new_diagnosis_code') or ''
        raw_name = cleaned_data.get('new_diagnosis_name') or ''
        # приводим код МКБ к заглавным буквам, чтобы не было одинаковых кодов в разном регистре
        new_code = raw_code.strip().upper()
        new_name = raw_name.strip()
        cleaned_data['new_diagnosis_code'] = new_code
        cleaned_data['new_diagnosis_name'] = new_name

        has_only_code = new_code and not new_name
        has_only_name = new_name and not new_code
        # нельзя заполнить только код или только название
        if has_only_code or has_only_name:
            raise forms.ValidationError(
                'Чтобы добавить новый диагноз, укажите и код МКБ, и его название.'
            )
        # если такой код уже есть в базе, показываем ошибку прямо под полем кода
        if new_code and Diagnosis.objects.filter(icd_code__iexact=new_code).exists():
            self.add_error(
                'new_diagnosis_code',
                f'Диагноз с кодом «{new_code}» уже есть в справочнике — выберите его в списке выше.',
            )

    def clean(self):
        cleaned_data = super().clean()
        doctor = cleaned_data.get('doctor')
        appt_date = cleaned_data.get('appt_date')
        appt_time = cleaned_data.get('appt_time')
        duration = cleaned_data.get('duration')
        if duration is None:
            duration = 10

        if doctor and appt_date and appt_time:
            self._check_time_overlap(doctor, appt_date, appt_time, duration)

        self._check_new_diagnosis(cleaned_data)
        return cleaned_data

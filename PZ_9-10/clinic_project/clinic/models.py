from django.db import models


class Diagnosis(models.Model):
    icd_code = models.CharField('Код МКБ', max_length=10, unique=True)
    name = models.CharField('Название', max_length=255)

    class Meta:
        verbose_name = 'Диагноз'
        verbose_name_plural = 'Диагнозы'
        ordering = ['icd_code']

    def __str__(self):
        return f'{self.icd_code} — {self.name}'


class Doctor(models.Model):
    full_name = models.CharField('ФИО', max_length=150)
    specialty = models.CharField('Специальность', max_length=100)
    cabinet = models.CharField('Кабинет', max_length=20)
    phone = models.CharField('Телефон', max_length=20)

    class Meta:
        verbose_name = 'Врач'
        verbose_name_plural = 'Врачи'
        ordering = ['full_name']

    def __str__(self):
        return f'{self.full_name} ({self.specialty})'


class Patient(models.Model):
    full_name = models.CharField('ФИО', max_length=150)
    birth_date = models.DateField('Дата рождения')
    policy = models.CharField('Полис ОМС', max_length=20, unique=True)
    phone = models.CharField('Телефон', max_length=20)

    class Meta:
        verbose_name = 'Пациент'
        verbose_name_plural = 'Пациенты'
        ordering = ['full_name']

    def __str__(self):
        return f'{self.full_name} ({self.policy})'


class Appointment(models.Model):
    # нельзя удалить врача или пациента, пока у него есть приёмы
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        related_name='appointments',
        verbose_name='Врач',
    )
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name='appointments',
        verbose_name='Пациент',
    )
    appt_date = models.DateField('Дата приёма')
    appt_time = models.TimeField('Время приёма')
    prescriptions = models.TextField('Назначения', blank=True, default='')
    # у одного приёма может быть несколько диагнозов (или ни одного)
    diagnoses = models.ManyToManyField(
        Diagnosis,
        through='AppointmentDiagnosis',
        related_name='appointments',
        verbose_name='Диагнозы',
        blank=True,
    )
    duration = models.PositiveIntegerField('Длительность, мин', default=10)
    # null=True нужен для старых записей, созданных до появления этого поля
    created_at = models.DateTimeField('Дата создания', auto_now_add=True, null=True)

    class Meta:
        verbose_name = 'Приём'
        verbose_name_plural = 'Приёмы'
        ordering = ['-appt_date', '-appt_time']

    def __str__(self):
        return f'{self.appt_date} {self.appt_time} — {self.patient.full_name}'


class AppointmentDiagnosis(models.Model):
    appointment = models.ForeignKey(
        'Appointment',
        on_delete=models.CASCADE,
        verbose_name='Приём',
    )
    diagnosis = models.ForeignKey(
        'Diagnosis',
        on_delete=models.PROTECT,
        verbose_name='Диагноз',
    )

    class Meta:
        verbose_name = 'Диагноз приёма'
        verbose_name_plural = 'Диагнозы приёмов'

    def __str__(self):
        return f'{self.appointment} — {self.diagnosis}'

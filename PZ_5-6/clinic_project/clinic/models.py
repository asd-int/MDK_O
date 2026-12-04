from django.db import models


class Diagnosis(models.Model):
    icd_code = models.CharField(max_length=10)
    name = models.CharField(max_length=255)

    def __str__(self):
        return f'{self.icd_code} — {self.name}'

class Doctor(models.Model):
    full_name = models.CharField(max_length=150)
    specialty = models.CharField(max_length=100)
    cabinet = models.CharField(max_length=20)
    phone = models.CharField(max_length=20)

    def __str__(self):
        return f'{self.full_name} ({self.specialty})'

class Patient(models.Model):
    full_name = models.CharField(max_length=150)
    birth_date = models.DateField()
    policy = models.CharField(max_length=20, unique=True)
    phone = models.CharField(max_length=20)

    def __str__(self):
        return f'{self.full_name} ({self.policy})'




class Appointment(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.RESTRICT, related_name='appointments', verbose_name='Врач')
    patient = models.ForeignKey(Patient, on_delete=models.RESTRICT, related_name='appointments', verbose_name='Пациент')
    appt_date = models.DateField('Дата приёма')
    appt_time = models.TimeField('Время приёма')
    prescriptions = models.TextField('Назначения', blank=True, default='')
    diagnoses = models.ManyToManyField(Diagnosis, through='AppointmentDiagnosis')
    duration = models.PositiveSmallIntegerField('Длительность, мин', default=10)

    def __str__(self):
        return f'{self.appt_date} {self.appt_time} — {self.patient.full_name}'


class AppointmentDiagnosis(models.Model):
    appointment = models.ForeignKey('Appointment', on_delete=models.CASCADE)
    diagnosis = models.ForeignKey('Diagnosis', on_delete=models.RESTRICT)

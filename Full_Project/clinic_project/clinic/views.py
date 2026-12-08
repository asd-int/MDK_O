from datetime import datetime
from django.contrib import messages
from django.db import transaction
from django.db.models import Count, ProtectedError
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AppointmentFilterForm, AppointmentForm, PatientForm
from .models import Appointment, Diagnosis, Doctor, Patient


def _parse_date(raw_date):
    try:
        return datetime.strptime(raw_date, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


def _attach_new_diagnosis(appointment, form):
    """Создаёт новый диагноз в справочнике и прикрепляет его к приёму."""
    new_code = form.cleaned_data.get('new_diagnosis_code')
    new_name = form.cleaned_data.get('new_diagnosis_name')
    if new_code and new_name:
        diagnosis = Diagnosis.objects.create(icd_code=new_code, name=new_name)
        appointment.diagnoses.add(diagnosis)


def _appointment_start(appointment):
    return (appointment.appt_date, appointment.appt_time)


class DateFilterMixin:
    date_field = 'appt_date'
    doctor_field = 'doctor'

    def get_queryset(self):
        qs = super().get_queryset()
        doctor = self.request.GET.get('doctor', '').strip()
        date_from = _parse_date(self.request.GET.get('date_from', '').strip())
        date_to = _parse_date(self.request.GET.get('date_to', '').strip())

        try:
            doctor_id = int(doctor)
        except ValueError:
            doctor_id = None

        # Собираем словарь фильтров с именами полей из настроек миксина
        filters = {}
        if doctor_id is not None and doctor_id > 0:
            filters[self.doctor_field] = doctor_id
        if date_from:
            filters[f'{self.date_field}__gte'] = date_from
        if date_to:
            filters[f'{self.date_field}__lte'] = date_to

        if filters:
            qs = qs.filter(**filters)
        return qs


class DoctorListView(ListView):
    model = Doctor
    template_name = 'clinic/doctor_list.html'
    context_object_name = 'doctors'

    def get_queryset(self):
        qs = (
            super()
            .get_queryset()
            .annotate(total_appointments=Count('appointments'))
            .order_by('full_name')
        )
        q = self.request.GET.get('q', '').replace('\x00', '').strip()
        specialty = self.request.GET.get('specialty', '').replace('\x00', '').strip()
        if q:
            qs = qs.filter(full_name__icontains=q)
        if specialty:
            qs = qs.filter(specialty=specialty)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        specialties = []
        for doctor in Doctor.objects.order_by('specialty'):
            if doctor.specialty not in specialties:
                specialties.append(doctor.specialty)
        context['specialties'] = specialties
        return context


class DoctorDetailView(DetailView):
    model = Doctor
    template_name = 'clinic/doctor_detail.html'
    context_object_name = 'doctor'

    def get_queryset(self):
        return super().get_queryset().prefetch_related(
            'appointments__patient', 'appointments__diagnoses'
        )

    def get_object(self, queryset=None):
        doctor = super().get_object(queryset)
        # Убираем часовой пояс, чтобы сравнивать с datetime.combine(дата, время)
        now = timezone.localtime().replace(tzinfo=None)

        appointments = sorted(doctor.appointments.all(), key=_appointment_start)
        upcoming = []
        past = []
        for appointment in appointments:
            start = datetime.combine(appointment.appt_date, appointment.appt_time)
            if start >= now:
                upcoming.append(appointment)
            else:
                past.append(appointment)

        past.reverse()
        doctor.total_appointments = len(appointments)
        doctor.upcoming = upcoming
        doctor.past = past
        return doctor


class AppointmentListView(DateFilterMixin, ListView):
    model = Appointment
    template_name = 'clinic/appointment_list.html'
    context_object_name = 'appointments'
    ordering = ['-appt_date', '-appt_time']
    paginate_by = 5

    def get_queryset(self):
        qs = (
            super()
            .get_queryset()
            .select_related('doctor', 'patient')
            .prefetch_related('diagnoses')
        )
        q = self.request.GET.get('q', '').replace('\x00', '').strip()
        if q:
            qs = qs.filter(patient__full_name__icontains=q)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = AppointmentFilterForm(self.request.GET or None)
        # Копируем GET-параметры (оригинал неизменяем) и убираем page,
        # чтобы в ссылках пагинации не дублировался номер страницы
        params = self.request.GET.copy()
        params.pop('page', None)
        context['query_string'] = params.urlencode()
        return context


class AppointmentDetailView(DetailView):
    model = Appointment
    template_name = 'clinic/appointment_detail.html'
    context_object_name = 'appointment'

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related('doctor', 'patient')
            .prefetch_related('diagnoses')
        )


class AppointmentCreateView(CreateView):
    model = Appointment
    form_class = AppointmentForm
    template_name = 'clinic/appointment_form.html'

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            _attach_new_diagnosis(self.object, form)
        messages.success(self.request, 'Запись на приём успешно создана!')
        return response

    def get_success_url(self):
        return reverse('clinic:appointment_detail', kwargs={'pk': self.object.pk})


class AppointmentUpdateView(UpdateView):
    model = Appointment
    form_class = AppointmentForm
    template_name = 'clinic/appointment_form.html'

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
            _attach_new_diagnosis(self.object, form)
        messages.success(self.request, 'Данные приёма успешно обновлены!')
        return response

    def get_success_url(self):
        return reverse('clinic:appointment_detail', kwargs={'pk': self.object.pk})


class AppointmentDeleteView(DeleteView):
    model = Appointment
    template_name = 'clinic/appointment_confirm_delete.html'
    success_url = reverse_lazy('clinic:appointment_list')

    def form_valid(self, form):
        messages.success(self.request, 'Запись на приём удалена!')
        return super().form_valid(form)


class PatientListView(ListView):
    model = Patient
    template_name = 'clinic/patient_list.html'
    context_object_name = 'patients'

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .prefetch_related('appointments__diagnoses')
            .annotate(diag_count=Count('appointments__diagnoses'))
            .order_by('full_name')
        )


class PatientCreateView(CreateView):
    model = Patient
    form_class = PatientForm
    template_name = 'clinic/patient_form.html'
    success_url = reverse_lazy('clinic:patient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Пациент успешно добавлен!')
        return super().form_valid(form)


class PatientUpdateView(UpdateView):
    model = Patient
    form_class = PatientForm
    template_name = 'clinic/patient_form.html'
    success_url = reverse_lazy('clinic:patient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Данные пациента обновлены!')
        return super().form_valid(form)


class PatientDeleteView(DeleteView):
    model = Patient
    template_name = 'clinic/patient_confirm_delete.html'
    success_url = reverse_lazy('clinic:patient_list')

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                'Нельзя удалить пациента: у него есть приёмы в истории.',
            )
            return redirect('clinic:patient_list')
        messages.success(self.request, 'Пациент удалён!')
        return response

from datetime import datetime
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Count, ProtectedError
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AppointmentFilterForm, AppointmentForm, PatientForm
from .models import Appointment, Doctor, Patient


def _parse_date(raw_date):
    try:
        return datetime.strptime(raw_date, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


class DateFilterMixin:
    date_field = 'appt_date'
    doctor_field = 'doctor'

    def get_queryset(self):
        qs = super().get_queryset()
        date_val = self.request.GET.get('date', '').strip()
        doctor = self.request.GET.get('doctor', '').strip()
        parsed_date = _parse_date(date_val)
        if parsed_date:
            qs = qs.filter(**{self.date_field: parsed_date})
        if doctor.isdigit():
            qs = qs.filter(**{self.doctor_field: int(doctor)})
        return qs


class DoctorListView(ListView):
    model = Doctor
    template_name = 'clinic/doctor_list.html'
    context_object_name = 'doctors'

    def get_queryset(self):
        qs = super().get_queryset().annotate(total_appointments=Count('appointments'))
        q = self.request.GET.get('q', '').strip()
        specialty = self.request.GET.get('specialty', '')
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
        now = timezone.localtime().replace(tzinfo=None)

        appointments = sorted(
            doctor.appointments.all(),
            key=lambda a: (a.appt_date, a.appt_time),
        )
        upcoming, past = [], []
        for a in appointments:
            start = datetime.combine(a.appt_date, a.appt_time)
            (upcoming if start >= now else past).append(a)

        doctor.total_appointments = len(appointments)
        doctor.upcoming = upcoming
        doctor.past = past[::-1]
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
        q = self.request.GET.get('q', '').strip()
        date_from = _parse_date(self.request.GET.get('date_from', '').strip())
        date_to = _parse_date(self.request.GET.get('date_to', '').strip())

        if q:
            qs = qs.filter(patient__full_name__icontains=q)
        if date_from:
            qs = qs.filter(appt_date__gte=date_from)
        if date_to:
            qs = qs.filter(appt_date__lte=date_to)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = AppointmentFilterForm(self.request.GET or None)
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
        messages.success(self.request, 'Запись на приём успешно создана!')
        return response

    def get_success_url(self):
        return reverse('clinic:appointment_detail', kwargs={'pk': self.object.pk})


class AppointmentUpdateView(LoginRequiredMixin, UpdateView):
    login_url = reverse_lazy('admin:login')
    model = Appointment
    form_class = AppointmentForm
    template_name = 'clinic/appointment_form.html'

    def form_valid(self, form):
        with transaction.atomic():
            response = super().form_valid(form)
        messages.success(self.request, 'Данные приёма успешно обновлены!')
        return response

    def get_success_url(self):
        return reverse('clinic:appointment_detail', kwargs={'pk': self.object.pk})


class AppointmentDeleteView(LoginRequiredMixin, DeleteView):
    login_url = reverse_lazy('admin:login')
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
        )


class PatientCreateView(CreateView):
    model = Patient
    form_class = PatientForm
    template_name = 'clinic/patient_form.html'
    success_url = reverse_lazy('clinic:patient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Пациент успешно добавлен!')
        return super().form_valid(form)


class PatientUpdateView(LoginRequiredMixin, UpdateView):
    login_url = reverse_lazy('admin:login')
    model = Patient
    form_class = PatientForm
    template_name = 'clinic/patient_form.html'
    success_url = reverse_lazy('clinic:patient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Данные пациента обновлены!')
        return super().form_valid(form)


class PatientDeleteView(LoginRequiredMixin, DeleteView):
    login_url = reverse_lazy('admin:login')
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

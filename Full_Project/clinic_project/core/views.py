from datetime import datetime
from django.db.models import Avg, Count
from django.shortcuts import render
from django.utils import timezone
from django.views.generic import TemplateView

from clinic.models import Appointment, Diagnosis, Doctor, Patient


def home(request):
    # убираем часовой пояс, чтобы можно было сравнивать с датой и временем из базы
    now = timezone.localtime().replace(tzinfo=None)

    future = (
        Appointment.objects
        .filter(appt_date__gte=now.date())
        .select_related('doctor', 'patient')
        .order_by('appt_date', 'appt_time')
    )
    # убираем сегодняшние приёмы, которые уже прошли, и берём первые 5
    upcoming = []
    for appointment in future:
        start = datetime.combine(appointment.appt_date, appointment.appt_time)
        if start >= now:
            upcoming.append(appointment)
        if len(upcoming) == 5:
            break

    return render(request, 'core/home.html', {
        'doctors_count': Doctor.objects.count(),
        'patients_count': Patient.objects.count(),
        'appointments_count': Appointment.objects.count(),
        'upcoming_appointments': upcoming,
    })


class StatsView(TemplateView):
    template_name = 'core/stats.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # считаем среднее время приёма в базе
        avg_result = Appointment.objects.aggregate(avg=Avg('duration'))
        context['doctors_count'] = Doctor.objects.count()
        context['patients_count'] = Patient.objects.count()
        context['diagnoses_count'] = Diagnosis.objects.count()
        context['avg_duration'] = round(avg_result['avg'] or 0)
        # сразу считаем, сколько приёмов у каждого врача
        context['doctors_stats'] = (
            Doctor.objects
            .annotate(appointments_count=Count('appointments'))
            .order_by('-appointments_count', 'full_name')
        )
        return context

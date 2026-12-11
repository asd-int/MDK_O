from django import template
from django.db.models import Count

from clinic.models import Appointment, Doctor

register = template.Library()


# тег выводит общее количество приёмов в любом шаблоне
@register.simple_tag
def total_appointments():
    return Appointment.objects.count()


# тег берёт самых загруженных врачей и подставляет их в свой мини-шаблон
@register.inclusion_tag('clinic/tags/busy_doctors.html')
def show_busy_doctors(count=3):
    doctors = Doctor.objects.annotate(
        appointments_count=Count('appointments')
    ).order_by('-appointments_count', 'full_name')[:count]
    return {'doctors': doctors}


# фильтр переводит минуты в строку вроде "1 ч 30 мин"
@register.filter
def duration_minutes(value):
    try:
        minutes = int(value)
    except (ValueError, TypeError):
        return value
    if minutes <= 0:
        return '0 мин'
    # считаем целые часы и оставшиеся минуты
    hours = minutes // 60
    mins = minutes % 60
    parts = []
    if hours:
        parts.append(f'{hours} ч')
    if mins:
        parts.append(f'{mins} мин')
    return ' '.join(parts)

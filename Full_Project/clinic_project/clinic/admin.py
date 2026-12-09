from django.contrib import admin
from .models import Appointment, AppointmentDiagnosis, Diagnosis, Doctor, Patient


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'specialty', 'cabinet', 'phone')
    list_filter = ('specialty',)
    search_fields = ('full_name', 'specialty', 'phone')
    ordering = ('full_name',)


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'birth_date', 'policy', 'phone')
    search_fields = ('full_name', 'policy', 'phone')
    ordering = ('full_name',)


@admin.register(Diagnosis)
class DiagnosisAdmin(admin.ModelAdmin):
    list_display = ('id', 'icd_code', 'name')
    search_fields = ('icd_code', 'name')
    ordering = ('icd_code',)


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('patient', 'doctor', 'doctor_specialty', 'appt_date', 'duration')
    list_filter = ('appt_date', 'doctor', 'doctor__specialty')
    search_fields = ('patient__full_name', 'doctor__full_name', 'prescriptions')
    ordering = ('-appt_date', '-appt_time')
    # подгружаем врача и пациента сразу, чтобы список в админке работал быстрее
    list_select_related = ('doctor', 'patient')
    autocomplete_fields = ('doctor', 'patient')
    # показываем дату создания только для чтения, менять её вручную нельзя
    readonly_fields = ('created_at',)
    actions = ('set_default_duration',)

    fieldsets = (
        ('Участники приёма', {
            'fields': ('doctor', 'patient'),
        }),
        ('Время и длительность', {
            'fields': ('appt_date', 'appt_time', 'duration'),
        }),
        ('Медицинские данные', {
            'fields': ('prescriptions',),
        }),
        ('Служебная информация', {
            'fields': ('created_at',),
        }),
    )

    # отдельная колонка в таблице админки для специальности врача
    def doctor_specialty(self, obj):
        return obj.doctor.specialty

    doctor_specialty.short_description = 'Специальность'
    doctor_specialty.admin_order_field = 'doctor__specialty'

    # кнопка в действиях админки для быстрой смены длительности сразу у нескольких записей
    @admin.action(description='Установить длительность 30 мин')
    def set_default_duration(self, request, queryset):
        updated = queryset.update(duration=30)
        self.message_user(request, f'Обновлено приёмов: {updated}')


@admin.register(AppointmentDiagnosis)
class AppointmentDiagnosisAdmin(admin.ModelAdmin):
    list_display = ('id', 'appointment', 'diagnosis')
    list_select_related = ('appointment__patient', 'diagnosis')
    autocomplete_fields = ('diagnosis',)

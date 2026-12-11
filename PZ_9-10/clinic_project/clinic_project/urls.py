from django.contrib import admin
from django.contrib.staticfiles import views as staticfiles_views
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # отдаём статику вручную, чтобы стили работали при DEBUG = False
    path('static/<path:path>', staticfiles_views.serve, {'insecure': True}),
    # сначала адреса поликлиники, потом главная и статистика
    path('', include('clinic.urls')),
    path('', include('core.urls')),
]

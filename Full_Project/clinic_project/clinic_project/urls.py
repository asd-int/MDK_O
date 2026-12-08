from django.contrib import admin
from django.contrib.staticfiles import views as staticfiles_views
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('static/<path:path>', staticfiles_views.serve, {'insecure': True}),
    path('', include('clinic.urls')),
    path('', include('core.urls')),
]

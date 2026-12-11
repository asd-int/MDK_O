from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('stats/', views.StatsView.as_view(), name='stats'),
]

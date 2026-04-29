from django.urls import path
from . import views

urlpatterns = [
    path('', views.register, name='register'),
    path('mark_attendance/', views.mark_attendance, name='mark_attendance'),
    path('admin_dashboard/', views.admin_dashboard, name='admin_dashboard'),
]
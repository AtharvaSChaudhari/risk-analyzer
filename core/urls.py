from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .auth_views import login_view, logout_view

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('add-bank/', views.add_bank, name='add_bank'),
    path('dashboard/', views.dashboard, name='dashboard'),
]

from django.urls import path
from . import api

urlpatterns = [
    path('analyze/', api.analyze, name='api_analyze'),
    path('analyze/latest/', api.analyze_latest, name='api_analyze_latest'),
]

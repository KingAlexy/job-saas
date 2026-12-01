from django.urls import path

from .views import search_job_view, result_list_view

urlpatterns = [
    path('search', search_job_view, name='search'),
    path('results', result_list_view, name='results'),
]

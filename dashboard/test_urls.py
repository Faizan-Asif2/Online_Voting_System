from django.http import HttpResponse
from django.urls import path

from config.urls import urlpatterns as project_urlpatterns


urlpatterns = [
    *project_urlpatterns,
    path('test-logout/', lambda request: HttpResponse(status=204), name='logout'),
    path('test-login/', lambda request: HttpResponse(status=200), name='login'),
]

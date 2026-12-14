from django.urls import path

from dashboard import views

urlpatterns = [
    path('', views.admin_dashboard, name='admin_dashboard'),
    path('audit/', views.audit_log, name='audit_log'),
    path('results/', views.admin_results, name='admin_results'),
    path('my-results/', views.voter_results, name='voter_results'),
]

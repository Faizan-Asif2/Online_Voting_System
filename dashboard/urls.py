from django.urls import include, path

from dashboard import registry_urls, views

urlpatterns = [
    path('', views.admin_dashboard, name='admin_dashboard'),
    path('audit/', views.audit_log, name='audit_log'),
    path('results/', views.admin_results, name='admin_results'),
    path('my-results/', views.voter_results, name='voter_results'),
    path('registry/', include(registry_urls)),
]

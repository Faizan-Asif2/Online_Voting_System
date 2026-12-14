from django.urls import path

from dashboard import registry_views

urlpatterns = [
    path('', registry_views.registry_home, name='registry_home'),
    path('constituencies/', registry_views.constituency_list, name='registry_constituencies'),
    path('constituencies/add/', registry_views.constituency_form, name='registry_constituency_add'),
    path('constituencies/<int:pk>/edit/', registry_views.constituency_form, name='registry_constituency_edit'),
    path('constituencies/<int:pk>/delete/', registry_views.constituency_delete, name='registry_constituency_delete'),
    path('parties/', registry_views.party_list, name='registry_parties'),
    path('parties/add/', registry_views.party_form, name='registry_party_add'),
    path('parties/<int:pk>/edit/', registry_views.party_form, name='registry_party_edit'),
    path('parties/<int:pk>/delete/', registry_views.party_delete, name='registry_party_delete'),
    path('candidates/', registry_views.candidate_list, name='registry_candidates'),
    path('candidates/add/', registry_views.candidate_form, name='registry_candidate_add'),
    path('candidates/<int:pk>/edit/', registry_views.candidate_form, name='registry_candidate_edit'),
    path('candidates/<int:pk>/delete/', registry_views.candidate_delete, name='registry_candidate_delete'),
    path('voters/', registry_views.voter_list, name='registry_voters'),
    path('voters/add/', registry_views.voter_form, name='registry_voter_add'),
    path('voters/<int:pk>/edit/', registry_views.voter_form, name='registry_voter_edit'),
    path('voters/<int:pk>/delete/', registry_views.voter_delete, name='registry_voter_delete'),
    path('voters/<int:pk>/toggle-active/', registry_views.voter_toggle_active, name='registry_voter_toggle_active'),
]

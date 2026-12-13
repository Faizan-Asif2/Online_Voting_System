from django.urls import path

from voting import views

urlpatterns = [
    path('', views.ballot_view, name='ballot'),
    path('receipt/', views.vote_receipt_view, name='vote_receipt'),
    path('receipt/download/', views.download_receipt_view, name='download_receipt'),
]

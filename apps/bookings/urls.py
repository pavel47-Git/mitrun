from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    path("espaces/<int:pk>/reserver/", views.book, name="book"),
    path("reservations/", views.my_bookings, name="mine"),
    path("reservations/<int:pk>/annuler/", views.client_cancel, name="cancel"),
    path("cotisations/<str:token>/", views.collection, name="collection"),
    path("cotisations/<str:token>/payer/", views.collection_pay, name="collection_pay"),
    path("cotisations/<str:token>/annuler/", views.collection_cancel, name="collection_cancel"),
    path("espace-pro/reservations/", views.received, name="received"),
    path("espace-pro/reservations/<int:pk>/action/", views.manager_action, name="manager_action"),
]

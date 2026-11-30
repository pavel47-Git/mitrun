from django.urls import path

from . import views

app_name = "events"

urlpatterns = [
    path("evenements/", views.event_list, name="list"),
    path("evenements/mes-inscriptions/", views.my_registrations, name="mine"),
    path("evenements/inscriptions/<int:pk>/annuler/", views.cancel_registration, name="cancel_registration"),
    path("evenements/<slug:slug>/", views.event_detail, name="detail"),
    path("evenements/<slug:slug>/inscription/", views.register, name="register"),
    path("espace-pro/evenements/", views.organized, name="organized"),
    path("espace-pro/evenements/nouveau/", views.event_create, name="create"),
    path("espace-pro/evenements/<int:pk>/modifier/", views.event_edit, name="edit"),
    path("espace-pro/evenements/<int:pk>/publier/", views.event_publish, name="publish"),
    path("espace-pro/evenements/<int:pk>/annuler/", views.event_cancel, name="cancel"),
    path("espace-pro/evenements/<int:pk>/inscriptions/", views.registrations, name="registrations"),
    path("espace-pro/evenements/inscriptions/<int:pk>/retirer/", views.remove_registration, name="remove_registration"),
]

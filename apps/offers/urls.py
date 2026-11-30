from django.urls import path

from . import views

app_name = "offers"

urlpatterns = [
    path("offres/", views.offer_list, name="list"),
    path("offres/<int:pk>/", views.offer_detail, name="detail"),
    path("offres/<int:pk>/souscrire/", views.subscribe, name="subscribe"),
    path("abonnements/", views.my_subscriptions, name="my_subscriptions"),
    path("espace-pro/offres/", views.my_offers, name="mine"),
    path("espace-pro/offres/nouvelle/", views.offer_create, name="create"),
    path("espace-pro/offres/<int:pk>/modifier/", views.offer_edit, name="edit"),
    path("espace-pro/offres/<int:pk>/basculer/", views.offer_toggle, name="toggle"),
    path("espace-pro/souscriptions/<int:pk>/seance/", views.use_session, name="use_session"),
]

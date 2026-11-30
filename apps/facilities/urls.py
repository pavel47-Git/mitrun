from django.urls import path

from . import views

app_name = "facilities"

urlpatterns = [
    path("espaces/", views.facility_list, name="list"),
    path("espaces/<int:pk>/", views.facility_detail, name="detail"),
    path("espaces/<int:pk>/disponibilites/", views.facility_availability, name="availability"),
    path("espace-pro/espaces/", views.my_facilities, name="mine"),
    path("espace-pro/espaces/nouveau/", views.facility_create, name="create"),
    path("espace-pro/espaces/<int:pk>/modifier/", views.facility_edit, name="edit"),
    path("espace-pro/espaces/<int:pk>/publication/", views.facility_toggle, name="toggle"),
]

from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [
    path("avis/<str:target_type>/<int:target_id>/", views.submit, name="submit"),
    path("avis/<int:pk>/supprimer/", views.delete, name="delete"),
    path("espace-pro/avis/", views.mine, name="mine"),
]

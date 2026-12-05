from django.urls import path

from . import views

app_name = "pro"

urlpatterns = [
    path("devenir-pro/", views.apply, name="apply"),
    path("espace-pro/profil-coach/", views.coach_profile, name="coach_profile"),
    path("compte/changer/", views.switch, name="switch"),
    path("back-office/demandes-pro/", views.review_list, name="review_list"),
    path("back-office/demandes-pro/<int:pk>/decision/", views.review_decision, name="review_decision"),
]

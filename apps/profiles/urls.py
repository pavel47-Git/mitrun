from django.urls import path

from . import views

app_name = "profiles"

urlpatterns = [
    path("coachs/", views.coach_list, name="coach_list"),
    path("profil/modifier/", views.profile_edit, name="edit"),
    path("membres/", views.member_list, name="members"),
    path("membres/<str:username>/", views.profile_detail, name="detail"),
    path("membres/<str:username>/suivre/", views.follow_toggle, name="follow"),
    path("membres/<str:username>/abonnes/", views.followers_list, name="followers"),
    path("membres/<str:username>/abonnements/", views.following_list, name="following"),
]

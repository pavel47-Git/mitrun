from django.urls import path

from . import views

app_name = "communities"

urlpatterns = [
    path("communautes/", views.community_list, name="list"),
    path("communautes/miennes/", views.my_communities, name="mine"),
    path("communautes/nouvelle/", views.community_create, name="create"),
    path("communautes/<slug:slug>/", views.community_detail, name="detail"),
    path("communautes/<slug:slug>/modifier/", views.community_edit, name="edit"),
    path("communautes/<slug:slug>/gerer/", views.community_manage, name="manage"),
    path("communautes/<slug:slug>/rejoindre/", views.community_join, name="join"),
    path("communautes/<slug:slug>/quitter/", views.community_leave, name="leave"),
    path("communautes/<slug:slug>/discussion/", views.community_chat, name="chat"),
    path("communautes/<slug:slug>/membres/<int:pk>/<str:action>/", views.member_action, name="member_action"),
]

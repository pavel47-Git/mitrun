from django.urls import path

from . import views

app_name = "messaging"

urlpatterns = [
    path("messages/", views.inbox, name="inbox"),
    path("messages/liste/", views.conversation_list, name="list"),
    path("messages/membres/", views.member_search, name="member_search"),
    path("messages/non-lus/", views.unread, name="unread"),
    path("messages/avec/<str:username>/", views.start, name="start"),
    path("messages/<int:pk>/", views.conversation_view, name="conversation"),
    path("messages/<int:pk>/envoyer/", views.send, name="send"),
    path("messages/<int:pk>/nouveaux/", views.poll, name="poll"),
    path("messages/<int:pk>/precedents/", views.older, name="older"),
    path("messages/message/<int:message_pk>/modifier/", views.edit, name="edit"),
]

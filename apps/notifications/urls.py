from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("notifications/", views.notification_list, name="list"),
    path("notifications/compteur/", views.notification_count, name="count"),
    path("notifications/tout-lire/", views.notification_read_all, name="read_all"),
    path("notifications/<int:pk>/", views.notification_open, name="open"),
]

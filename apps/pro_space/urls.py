from django.urls import path

from . import views

app_name = "pro_space"

urlpatterns = [
    path("espace-pro/", views.home, name="home"),
    path("espace-pro/statistiques/", views.live, name="live"),
    path("espace-pro/statistiques/export.csv", views.export_stats, name="export_stats"),
    path("espace-pro/revenus/", views.revenue, name="revenue"),
    path("espace-pro/revenus/export.csv", views.export_transactions, name="export_transactions"),
]

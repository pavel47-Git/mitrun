from django.urls import path

from . import password_reset, views

app_name = "accounts"

urlpatterns = [
    path("connexion/", views.login_view, name="login"),
    path("inscription/", views.register_view, name="register"),
    path("deconnexion/", views.logout_view, name="logout"),
    path("mon-espace/", views.dashboard, name="dashboard"),
    path("mot-de-passe-oublie/", password_reset.RequestView.as_view(), name="password_reset"),
    path("mot-de-passe-oublie/envoye/", password_reset.SentView.as_view(), name="password_reset_sent"),
    path("mot-de-passe/nouveau/<uidb64>/<token>/", password_reset.ConfirmView.as_view(), name="password_reset_confirm"),
    path("mot-de-passe/modifie/", password_reset.DoneView.as_view(), name="password_reset_done"),
]

from django.urls import path

from . import views

app_name = "backoffice"

urlpatterns = [
    path("back-office/", views.dashboard, name="dashboard"),
    path("back-office/live.json", views.live, name="live"),
    path("back-office/pilotage/", views.pilotage, name="pilotage"),
    path("back-office/moderation/", views.moderation, name="moderation"),
    path("back-office/parametres/", views.settings_view, name="settings"),
    path("back-office/visuels-du-site/", views.visuals, name="visuals"),
    path("back-office/visuels-du-site/<str:key>/envoyer/", views.visual_upload, name="visual_upload"),
    path("back-office/visuels-du-site/<str:key>/origine/", views.visual_reset, name="visual_reset"),
    path("back-office/<slug:key>/", views.section_list, name="list"),
    path("back-office/<slug:key>/ajouter/", views.section_create, name="create"),
    path("back-office/<slug:key>/<int:pk>/", views.section_detail, name="detail"),
    path("back-office/<slug:key>/<int:pk>/modifier/", views.section_edit, name="edit"),
    path("back-office/<slug:key>/<int:pk>/supprimer/", views.section_delete, name="delete"),
    path("back-office/<slug:key>/<int:pk>/action/<slug:name>/", views.section_action, name="action"),
]

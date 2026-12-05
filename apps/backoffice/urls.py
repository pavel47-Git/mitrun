from django.urls import path

from . import views

app_name = "backoffice"

urlpatterns = [
    path("back-office/", views.dashboard, name="dashboard"),
    path("back-office/live.json", views.live, name="live"),
    path("back-office/pilotage/", views.pilotage, name="pilotage"),
    path("back-office/statistiques/", views.stats_index, name="stats_index"),
    path("back-office/statistiques/<slug:domain>/", views.stats_page, name="stats"),
    path("back-office/moderation/", views.moderation, name="moderation"),
    path("back-office/parametres/", views.settings_view, name="settings"),
    path("back-office/visuels-du-site/", views.visuals, name="visuals"),
    path("back-office/visuels-du-site/<str:key>/envoyer/", views.visual_upload, name="visual_upload"),
    path("back-office/visuels-du-site/<str:key>/origine/", views.visual_reset, name="visual_reset"),
    path("back-office/visuels-du-site/<str:key>/annuler/", views.visual_undo, name="visual_undo"),
    path("back-office/visuels-du-site/<str:key>/mode/", views.visual_mode, name="visual_mode"),
    path("back-office/visuels-du-site/<str:key>/version/<int:version_id>/", views.visual_restore, name="visual_restore"),
    path("back-office/visuels-du-site/<str:key>/version/<int:version_id>/supprimer/", views.visual_version_delete,
         name="visual_version_delete"),
    path("back-office/<slug:key>/", views.section_list, name="list"),
    path("back-office/<slug:key>/ajouter/", views.section_create, name="create"),
    path("back-office/<slug:key>/<int:pk>/", views.section_detail, name="detail"),
    path("back-office/<slug:key>/<int:pk>/modifier/", views.section_edit, name="edit"),
    path("back-office/<slug:key>/<int:pk>/supprimer/", views.section_delete, name="delete"),
    path("back-office/<slug:key>/<int:pk>/action/<slug:name>/", views.section_action, name="action"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/mode/", views.image_mode, name="image_mode"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/remplacer/", views.image_replace, name="image_replace"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/annuler/", views.image_undo, name="image_undo"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/origine/", views.image_original, name="image_original"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/retirer/", views.image_clear, name="image_clear"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/version/<int:version_id>/", views.image_restore,
         name="image_restore"),
    path("back-office/<slug:key>/<int:pk>/image/<slug:field>/version/<int:version_id>/supprimer/",
         views.image_version_delete, name="image_version_delete"),
]

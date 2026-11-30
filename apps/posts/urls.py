from django.urls import path

from . import views

app_name = "posts"

urlpatterns = [
    path("publications/", views.feed, name="feed"),
    path("publications/miennes/", views.mine, name="mine"),
    path("publications/nouvelle/", views.post_create, name="create"),
    path("publications/<int:pk>/", views.post_detail, name="detail"),
    path("publications/<int:pk>/modifier/", views.post_edit, name="edit"),
    path("publications/<int:pk>/supprimer/", views.post_delete, name="delete"),
    path("publications/<int:pk>/partager/", views.post_share, name="share"),
    path("publications/<int:pk>/jaime/", views.post_like, name="like"),
    path("publications/<int:pk>/commentaires/", views.comments_fragment, name="comments"),
    path("publications/<int:pk>/commenter/", views.comment_create, name="comment"),
    path("commentaires/<int:pk>/jaime/", views.comment_like, name="comment_like"),
    path("commentaires/<int:pk>/supprimer/", views.comment_delete, name="comment_delete"),
    path("membres/<str:username>/onglets/<str:tab>/", views.profile_tab, name="profile_tab"),
    path("stories/nouvelle/", views.story_create, name="story_create"),
    path("stories/membre/<str:username>/", views.story_feed, name="story_feed"),
    path("stories/<int:pk>/vue/", views.story_view, name="story_view"),
    path("stories/<int:pk>/reaction/", views.story_react, name="story_react"),
    path("stories/<int:pk>/vues/", views.story_viewers, name="story_viewers"),
    path("stories/<int:pk>/supprimer/", views.story_delete, name="story_delete"),
]

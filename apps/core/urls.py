from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("recherche/", views.search, name="search"),
    path("decouvrir/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("design/", views.design_system, name="design_system"),
    path("conditions-generales/", views.terms, name="terms"),
    path("conditions-professionnelles/", views.pro_terms, name="pro_terms"),
]

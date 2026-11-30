from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("paiement/<str:reference>/", views.checkout, name="checkout"),
    path("paiement/<str:reference>/passerelle/", views.gateway, name="gateway"),
    path("paiement/<str:reference>/relancer/", views.retry, name="retry"),
]

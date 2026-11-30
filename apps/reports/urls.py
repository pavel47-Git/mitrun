from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("signaler/<str:kind>/<int:pk>/", views.report_create, name="create"),
]

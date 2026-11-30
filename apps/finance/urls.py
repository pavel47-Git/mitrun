from django.urls import path

from . import views

app_name = "finance"

urlpatterns = [
    path("recus/", views.my_receipts, name="my_receipts"),
    path("recus/verifier/", views.receipt_lookup, name="receipt_lookup"),
    path("recus/verifier/<str:token>/", views.receipt_verify, name="receipt_verify"),
    path("recus/<str:number>/", views.receipt_detail, name="receipt_detail"),
    path("recus/<str:number>/telecharger/", views.receipt_download, name="receipt_download"),
    path("espace-pro/booster-verifie/", views.pro_options, name="pro_options"),
    path("espace-pro/booster/acheter/", views.booster_buy, name="booster_buy"),
    path("espace-pro/verifie/demander/", views.verification_request, name="verification_request"),
    path("parrainage/", views.referral_page, name="referral"),
    path("back-office/certifications/", views.certifications, name="certifications"),
    path("back-office/certifications/<int:pk>/decision/", views.certification_decision, name="certification_decision"),
]

from django.urls import path

from . import views

app_name = "marketplace"

urlpatterns = [
    # Catalogue
    path("boutique/", views.product_list, name="product_list"),
    path("boutique/produits/<int:pk>/", views.product_detail, name="product_detail"),
    path("boutiques/<slug:slug>/", views.shop_detail, name="shop_detail"),
    # Panier
    path("panier/", views.cart, name="cart"),
    path("panier/apercu/", views.cart_preview, name="cart_preview"),
    path("panier/ajouter/<int:pk>/", views.cart_add, name="cart_add"),
    path("panier/lignes/<int:pk>/", views.cart_update, name="cart_update"),
    path("panier/lignes/<int:pk>/retirer/", views.cart_remove, name="cart_remove"),
    # Commandes (acheteur)
    path("commande/", views.checkout, name="checkout"),
    path("commandes/", views.my_orders, name="my_orders"),
    path("commandes/<str:reference>/", views.order_detail, name="order_detail"),
    path("commandes/<str:reference>/annuler/", views.order_cancel, name="order_cancel"),
    path("commandes/<str:reference>/reception/", views.order_confirm, name="order_confirm"),
    # Espace vendeur
    path("espace-pro/boutique/", views.my_shop, name="my_shop"),
    path("espace-pro/produits/", views.my_products, name="my_products"),
    path("espace-pro/produits/nouveau/", views.product_create, name="product_create"),
    path("espace-pro/produits/<int:pk>/modifier/", views.product_edit, name="product_edit"),
    path("espace-pro/produits/<int:pk>/basculer/", views.product_toggle, name="product_toggle"),
    path("espace-pro/commandes/", views.orders_received, name="orders_received"),
    path(
        "espace-pro/commandes/<str:reference>/<str:action>/", views.seller_order_action, name="seller_order_action"
    ),
]

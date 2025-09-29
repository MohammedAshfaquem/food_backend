from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (ProductViewSet, RegisterView, CartView, add_to_cart, update_cart_item, view_wishlist,create_order,cancel_order,
                    add_to_wishlist,move_wishlist_to_cart, OrderViewSet,UserProfileView,verify_payment,checkout_page,delete_cart_item,delete_wishlist_item)
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


router = DefaultRouter()
router.register('products', ProductViewSet, basename='product')
router.register("orders", OrderViewSet, basename="orders")

urlpatterns = [
    path("", include(router.urls)),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path('profile/', UserProfileView.as_view(), name='user-profile'),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/add/", add_to_cart, name="add-to-cart"),
    path("cart/item/<int:item_id>/update/", update_cart_item, name="update-cart-item"),
    path("cart/item/<int:item_id>/delete/", delete_cart_item, name="delete-cart-item"),
    path("wishlist/",view_wishlist , name="view-wishlist"),
    path("wishlist/add/", add_to_wishlist, name="add-to-wishlist"),
    path("wishlist/move-to-cart/",move_wishlist_to_cart,name='move-to-cart'),
    path("wishlist/item/<int:product_id>/delete/", delete_wishlist_item, name="delete-wishlist-item"),
    path("order/create/", create_order, name="create-order"),
    path("checkout/<int:order_id>/", checkout_page, name="checkout_page"),
    path("order/<int:order_id>/cancel/", cancel_order, name="cancel-order"),
    path("verify-payment/", verify_payment, name="verify_payment"),
]

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    ProductViewSet,
    RegisterView,
    CartView,
    add_to_cart,
    update_cart_item,
    delete_cart_item,
    clear_cart,
    add_to_wishlist,
    view_wishlist,
    move_wishlist_to_cart,
    delete_wishlist_item,
    toggle_user_block,
    PasswordResetView,
    PasswordResetConfirmView,
    OrderViewSet,
    UserProfileView,
    UserListView,
    UserDetailView,
    AdminStatsView,
    admin_list_orders,
    admin_list_users,
    admin_user_detail,
    total_products_purchased,
    total_revenue,
    create_razorpay_order,
    verify_razorpay_payment,
    admin_update_order_status,
    MyTokenObtainPairView,
    top_favorited_products,
    rate_product
)

router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("orders", OrderViewSet, basename="orders")

urlpatterns = [
    path("", include(router.urls)),
    
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/token/", MyTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/login/", MyTokenObtainPairView.as_view(), name="login"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/password-reset/", PasswordResetView.as_view(), name="password-reset"),
    path("auth/password-reset-confirm/<uidb64>/<token>/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    
    path("profile/", UserProfileView.as_view(), name="user-profile"),
    path("users/", UserListView.as_view(), name="all-users"),
    path("users/<int:id>/", UserDetailView.as_view(), name="user-detail"),

    path("cart/", CartView.as_view(), name="cart"),
    path("cart/add/", add_to_cart, name="add-to-cart"),
    path("cart/item/<int:item_id>/update/", update_cart_item, name="update-cart-item"),
    path("cart/item/<int:item_id>/delete/", delete_cart_item, name="delete-cart-item"),
    path("cart/clear/", clear_cart, name="clear-cart"),

    path("wishlist/", view_wishlist, name="view-wishlist"),
    path("wishlist/add/", add_to_wishlist, name="add-to-wishlist"),
    path("wishlist/move-to-cart/", move_wishlist_to_cart, name="move-to-cart"),
    path("wishlist/item/<int:product_id>/delete/", delete_wishlist_item, name="delete-wishlist-item"),
    
    path('order-item/<int:order_item_id>/rate/', rate_product, name='rate_product'),

    path("admin/stats/", AdminStatsView.as_view(), name="admin-stats"),
    path("admin/orders/", admin_list_orders, name="admin-list-orders"),
    path("admin/users/", admin_list_users, name="admin-list-users"),
    path("admin/users/<int:user_id>/", admin_user_detail, name="admin-user-detail"),
    path("admin/reports/products-purchased/", total_products_purchased, name="admin-products-purchased"),
    path("admin/reports/total-revenue/", total_revenue, name="admin-total-revenue"),
    path("admin/reports/top-favorites/", top_favorited_products, name="admin-top-favorites"),
    path("admin/orders/<int:order_id>/status/", admin_update_order_status, name="admin-update-order-status"),
    path('users/<int:user_id>/block-toggle/', toggle_user_block, name="toggle-user-block"),

    path("razorpay/create-order/", create_razorpay_order, name="create-razorpay-order"),
    path("razorpay/verify-payment/", verify_razorpay_payment, name="verify-razorpay-payment"),
]
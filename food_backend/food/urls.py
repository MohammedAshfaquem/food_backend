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
    admin_most_wishlisted_products,
    create_razorpay_order,
    verify_razorpay_payment,
    admin_update_order_status,
    MyTokenObtainPairView,
    top_favorited_products
)

router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("orders", OrderViewSet, basename="orders")

urlpatterns = [
    path("", include(router.urls)),

    # 🔐 Auth
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/token/", MyTokenObtainPairView.as_view(), name="token_obtain_pair"),  # main login
    path("auth/login/", MyTokenObtainPairView.as_view(), name="login"),  # alias for frontend
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    # 👤 User
    path("profile/", UserProfileView.as_view(), name="user-profile"),
    path("users/", UserListView.as_view(), name="all-users"),
    path("users/<int:id>/", UserDetailView.as_view(), name="user-detail"),

    # 🛒 Cart
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/add/", add_to_cart, name="add-to-cart"),
    path("cart/item/<int:item_id>/update/", update_cart_item, name="update-cart-item"),
    path("cart/item/<int:item_id>/delete/", delete_cart_item, name="delete-cart-item"),
    path("cart/clear/", clear_cart, name="clear-cart"),

    # ❤️ Wishlist
    path("wishlist/", view_wishlist, name="view-wishlist"),
    path("wishlist/add/", add_to_wishlist, name="add-to-wishlist"),
    path("wishlist/move-to-cart/", move_wishlist_to_cart, name="move-to-cart"),
    path("wishlist/item/<int:product_id>/delete/", delete_wishlist_item, name="delete-wishlist-item"),

    # 📊 Admin
    path("admin/stats/", AdminStatsView.as_view(), name="admin-stats"),
    path("admin/orders/", admin_list_orders, name="admin-list-orders"),
    path("admin/users/", admin_list_users, name="admin-list-users"),
    path("admin/users/<int:user_id>/", admin_user_detail, name="admin-user-detail"),
    path("admin/reports/products-purchased/", total_products_purchased, name="admin-products-purchased"),
    path("admin/reports/total-revenue/", total_revenue, name="admin-total-revenue"),
    path("admin/reports/most-wishlisted/", admin_most_wishlisted_products, name="admin-most-wishlisted"),
    path("admin/reports/top-favorites/", top_favorited_products, name="admin-top-favorites"),
    path("admin/orders/<int:order_id>/status/", admin_update_order_status, name="admin-update-order-status"),

    # 💳 Razorpay
    path("razorpay/create-order/", create_razorpay_order, name="create-razorpay-order"),
    path("razorpay/verify-payment/", verify_razorpay_payment, name="verify-razorpay-payment"),
]
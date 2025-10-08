from rest_framework import viewsets, generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework_simplejwt.views import TokenObtainPairView
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User
from django.db.models import Sum, Count
from django.conf import settings
from django.core.mail import send_mail
from django.utils.encoding import force_str
from django.db.models import Count, Sum, F,Avg
from datetime import datetime, timedelta
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode,urlsafe_base64_decode

from django.utils.encoding import force_bytes
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import razorpay
import hmac, hashlib
from decimal import Decimal, InvalidOperation
from .models import Product, Cart, CartItem, WishlistItem, Order, OrderItem
from .serializers import (
    ProductSerializer, CartSerializer, CartItemSerializer,
    WishlistSerializer, OrderSerializer, RegisterSerializer,
    UserSerializer, AdminUserSerializer, MyTokenObtainPairSerializer
)



def api_response(success=True, message="", data=None, status_code=200):
    return Response({
        "success": success,
        "message": message,
        "data": data,
        "status_code": status_code
    }, status=status_code)


class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        data = {"username": user.username, "email": user.email}
        return api_response(True, "User registered successfully", data, 201)


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return api_response(True, "User Profile", serializer.data, 200)


class UserListView(generics.ListAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = UserSerializer
    queryset = User.objects.all()


class UserDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = UserSerializer
    queryset = User.objects.all()
    lookup_field = 'id'


class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_staff


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all().order_by('-created_at')
    serializer_class = ProductSerializer
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAdminOrReadOnly]


class CartView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CartSerializer

    def get(self, request, *args, **kwargs):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = self.get_serializer(cart)
        return api_response(True, "Cart retrieved successfully", serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_to_cart(request):
    product_id = request.data.get("product_id")
    qty = int(request.data.get("qty", 1))
    if not product_id:
        return api_response(False, "product_id is required", None, 400)
    product = get_object_or_404(Product, pk=product_id)
    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart_item, _ = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"qty": 0})
    total_qty = cart_item.qty + qty
    if total_qty > product.inventory:
        cart_item.qty = product.inventory
        cart_item.save()
        return api_response(False, f"Only {product.inventory} items available",
                            {"product_id": product.id, "qty": cart_item.qty}, 400)
    cart_item.qty = total_qty
    cart_item.save()
    return api_response(True, "Product added to cart", {"product_id": product.id, "qty": cart_item.qty}, 200)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def update_cart_item(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    qty = int(request.data.get("qty", cart_item.qty))
    if qty <= 0:
        cart_item.delete()
        return api_response(True, "Item removed from cart", None)
    if qty > cart_item.product.inventory:
        cart_item.qty = cart_item.product.inventory
        cart_item.save()
        return api_response(False, f"Only {cart_item.product.inventory} items available",
                            {"qty": cart_item.qty}, 400)
    cart_item.qty = qty
    cart_item.save()
    return api_response(True, "Cart item updated", {"qty": cart_item.qty}, 200)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_cart_item(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    cart_item.delete()
    return api_response(True, "Cart item removed successfully", None, 200)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def clear_cart(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart.items.all().delete()
    return api_response(True, "Cart cleared successfully")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_to_wishlist(request):
    product_id = request.data.get("product_id")
    wishlist_item, created = WishlistItem.objects.get_or_create(user=request.user, product_id=product_id)
    if created:
        return api_response(True, "Added to wishlist", {"product_id": product_id}, 201)
    return api_response(False, "Already in wishlist", {"product_id": product_id}, 400)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def view_wishlist(request):
    wishlist_items = WishlistItem.objects.filter(user=request.user)
    serializer = WishlistSerializer(wishlist_items, many=True)
    return api_response(True, "Wishlist retrieved successfully", serializer.data, 200)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def move_wishlist_to_cart(request):
    product_id = request.data.get("product_id")
    wishlist_item = get_object_or_404(WishlistItem, user=request.user, product_id=product_id)
    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product_id=product_id, defaults={"qty": 1})
    if not created:
        cart_item.qty += 1
        cart_item.save()
    wishlist_item.delete()
    return api_response(True, "Moved to cart", {"product_id": product_id}, 200)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_wishlist_item(request, product_id):
    wishlist_item = get_object_or_404(WishlistItem, user=request.user, product_id=product_id)
    wishlist_item.delete()
    return api_response(True, "Wishlist item removed successfully", None, 200)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_razorpay_order(request):
    user = request.user
    data = request.data
    try:
        amount_rupees = Decimal(str(data.get("amount", "0")))
    except (InvalidOperation, TypeError):
        return api_response(False, "Invalid amount", None, 400)

    amount_paise = int(amount_rupees * 100)

    if amount_paise <= 0:
        return api_response(False, "Invalid amount", None, 400)

    try:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        order_data = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": f"order_rcpt_{user.id}",
            "payment_capture": 1,
        }
        order = client.order.create(data=order_data)
        return api_response(True, "Razorpay order created", {
            "order_id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"]
        })
    except Exception as e:
        return api_response(False, f"Razorpay order creation failed: {str(e)}", None, 500)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def verify_razorpay_payment(request):
    data = request.data
    user = request.user

    razorpay_order_id = data.get("razorpay_order_id")
    razorpay_payment_id = data.get("razorpay_payment_id")
    razorpay_signature = data.get("razorpay_signature")

    if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
        return api_response(False, "Missing Razorpay parameters", None, 400)

    generated_signature = hmac.new(
        bytes(settings.RAZORPAY_KEY_SECRET, "utf-8"),
        msg=bytes(f"{razorpay_order_id}|{razorpay_payment_id}", "utf-8"),
        digestmod=hashlib.sha256
    ).hexdigest()

    if generated_signature != razorpay_signature:
        return api_response(False, "Invalid Razorpay signature", None, 400)

    try:
        order = Order.objects.create(
            user=user,
            name=data.get("name", ""),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            address=data.get("address", ""),
            city=data.get("city", ""),
            state=data.get("state", ""),
            pincode=data.get("pincode", ""),
            total_amount=Decimal(data.get("amount", 0)),
            razorpay_order_id=razorpay_order_id,
            razorpay_payment_id=razorpay_payment_id,
            status="PENDING"
        )

        items = data.get("items", [])
        for item in items:
            OrderItem.objects.create(
                order=order,
                product_id=item["product_id"],
                qty=item["qty"],
                price=Decimal(item["price"])
            )

        serializer = OrderSerializer(order)
        return api_response(True, "Payment verified and order created", serializer.data)
    except Exception as e:
        return api_response(False, f"Order creation failed: {str(e)}", None, 500)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related('items__product').order_by("-created_at")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context


class AdminStatsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        year = request.query_params.get("year")
        if year:
            year = int(year)

        # Basic counts
        total_users = User.objects.count()
        total_products = Product.objects.count()
        total_orders = Order.objects.count()

        # Orders by status
        orders_by_status = Order.objects.values('status').annotate(count=Count('id'))
        status_counts = {item['status']: item['count'] for item in orders_by_status}
        pending_orders = status_counts.get('PENDING', 0)
        processing_orders = status_counts.get('PROCESSING', 0)
        delivered_orders = status_counts.get('DELIVERED', 0)

        # Filter delivered orders by year if provided
        delivered_orders_qs = OrderItem.objects.filter(order__status="DELIVERED")
        if year:
            delivered_orders_qs = delivered_orders_qs.filter(order__created_at__year=year)

        total_revenue = delivered_orders_qs.aggregate(revenue=Sum(F('price') * F('qty')))['revenue'] or 0.0

        # Weekly revenue for selected year
        weekly_revenue = []
        if year:
            for week in range(1, 53):  # 52 weeks
                week_total = delivered_orders_qs.filter(order__created_at__week=week).aggregate(
                    revenue=Sum(F('price') * F('qty'))
                )['revenue'] or 0.0
                weekly_revenue.append({
                    "day": f"Week {week}",
                    "revenue": float(week_total)
                })
        else:
            # default last 7 days (keep your old logic)
            end_date = datetime.now()
            start_date = end_date - timedelta(days=6)
            days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
            for i in range(7):
                current_date = start_date + timedelta(days=i)
                day_start = current_date.replace(hour=0, minute=0, second=0, microsecond=0)
                day_end = day_start + timedelta(days=1)
                day_revenue = delivered_orders_qs.filter(
                    order__created_at__gte=day_start,
                    order__created_at__lt=day_end
                ).aggregate(revenue=Sum(F('price') * F('qty')))['revenue'] or 0.0
                weekly_revenue.append({
                    'day': days[current_date.weekday()],
                    'revenue': float(day_revenue)
                })

        status_data = [
            {'name': 'Pending', 'value': pending_orders},
            {'name': 'Processing', 'value': processing_orders},
            {'name': 'Delivered', 'value': delivered_orders}
        ]

        data = {
            "total_users": total_users,
            "total_products": total_products,
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "processing_orders": processing_orders,
            "delivered_orders": delivered_orders,
            "total_revenue": float(total_revenue),
            "weekly_revenue": weekly_revenue,
            "status_data": status_data
        }

        return api_response(True, "Admin stats retrieved successfully", data, 200)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def admin_list_orders(request):
    status_filter = request.query_params.get('status', None)
    orders_query = Order.objects.all().prefetch_related('items__product').order_by('-created_at')
    
    if status_filter and status_filter.upper() in ['PENDING', 'PROCESSING', 'DELIVERED']:
        orders_query = orders_query.filter(status=status_filter.upper())
    
    serializer = OrderSerializer(orders_query, many=True, context={"request": request})
    return api_response(True, "Orders retrieved successfully", serializer.data, 200)


@api_view(["PATCH"])
@permission_classes([permissions.IsAdminUser])
def toggle_user_block(request, user_id):
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return api_response(False, "User not found", None, 404)

    is_block = request.data.get("isBlock")
    if is_block is None:
        return api_response(False, "'isBlock' is required", None, 400)

    user.is_active = not is_block
    user.save()

    return api_response(True, f"User {'blocked' if is_block else 'unblocked'}", {"id": user.id, "isBlock": is_block}, 200)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def admin_list_users(request):
    users = User.objects.all()
    serializer = AdminUserSerializer(users, many=True)
    return api_response(True, "All users retrieved successfully", serializer.data, 200)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def admin_user_detail(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        serializer = AdminUserSerializer(user, context={"request": request})
        return api_response(True, "User details retrieved successfully", serializer.data, 200)
    except User.DoesNotExist:
        return api_response(False, "User not found", None, 404)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def total_products_purchased(request):
    data = []
    products = Product.objects.all()
    for product in products:
        total_qty = OrderItem.objects.filter(product=product).aggregate(total=Sum('qty'))['total'] or 0
        data.append({"product_id": product.id, "title": product.title, "total_purchased": total_qty})
    return api_response(True, "Total products purchased retrieved", data, 200)


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def total_revenue(request):
    total = Order.objects.filter(status="DELIVERED").aggregate(total=Sum('total_amount'))['total'] or 0
    return api_response(True, "Total revenue retrieved", {"total_revenue": total}, 200)


@api_view(["PATCH"])
@permission_classes([permissions.IsAdminUser])
def admin_update_order_status(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    new_status = request.data.get("status")

    if not new_status:
        return api_response(False, "'status' is required", None, 400)

    valid_statuses = {key for key, _ in Order.STATUS_CHOICES}
    if new_status not in valid_statuses:
        return api_response(False, f"Invalid status. Allowed: {', '.join(sorted(valid_statuses))}", None, 400)

    order.status = new_status
    order.save()

    serializer = OrderSerializer(order)
    return api_response(True, "Order status updated", serializer.data, 200)


class MyTokenObtainPairView(TokenObtainPairView):
    serializer_class = MyTokenObtainPairSerializer


@api_view(["GET"])
@permission_classes([permissions.IsAdminUser])
def top_favorited_products(request):
    product_counts = (
        WishlistItem.objects
        .values("product")
        .annotate(favorites_count=Count("id"))
        .order_by("-favorites_count")[:6]
    )

    product_ids = [row["product"] for row in product_counts]
    products = Product.objects.filter(id__in=product_ids)
    product_map = {p.id: p for p in products}
    
    response_data = []
    for row in product_counts:
        product = product_map.get(row["product"])
        if product:
            response_data.append({
                "id": product.id,
                "title": product.title,
                "image": product.image.url if getattr(product.image, 'url', None) else None,
                "favorites_count": row["favorites_count"],
            })

    return api_response(True, "Top favorited products retrieved", response_data, 200)


class PasswordResetView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get("email")
        if not email:
            return Response({"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({"message": "If this email exists, a reset link has been sent."})

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5174")
        reset_link = f"{frontend_url}/reset-password/{uid}/{token}"

        send_mail(
            "Reset Your Password",
            f"Hi {user.username},\n\nClick below to reset your password:\n{reset_link}\n\nIf you didn’t request this, ignore this email.",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )

        return Response({"message": "If this email exists, a reset link has been sent."})


@method_decorator(csrf_exempt, name='dispatch')
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]  # allow unauthenticated users

    def post(self, request, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except (User.DoesNotExist, ValueError, TypeError):
            return Response({"error": "Invalid user"}, status=400)

        if not default_token_generator.check_token(user, token):
            return Response({"error": "Invalid or expired token"}, status=400)

        password = request.data.get("password")
        if not password:
            return Response({"error": "Password required"}, status=400)

        user.set_password(password)
        user.save()
        return Response({"message": "Password reset successful"}, status=200)
    
    
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rate_product(request, order_item_id):
    try:
        order_item = OrderItem.objects.get(id=order_item_id, order__user=request.user)
        if order_item.order.status != "DELIVERED":
            return Response({"success": False, "message": "Order not delivered yet"}, status=status.HTTP_400_BAD_REQUEST)

        rating = int(request.data.get("rating", 0))
        if rating < 1 or rating > 5:
            return Response({"success": False, "message": "Rating must be between 1 and 5"}, status=status.HTTP_400_BAD_REQUEST)

        order_item.rating = rating
        order_item.save()

        # Update product average rating
        avg_rating = OrderItem.objects.filter(product=order_item.product, rating__isnull=False).aggregate(avg=Avg('rating'))['avg']
        order_item.product.rating = avg_rating
        order_item.product.save()

        return Response({"success": True, "message": "Rating submitted successfully", "avg_rating": avg_rating}, status=status.HTTP_200_OK)

    except OrderItem.DoesNotExist:
        return Response({"success": False, "message": "Order item not found"}, status=status.HTTP_404_NOT_FOUND)
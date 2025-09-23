from rest_framework import viewsets, generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import Product, Cart, CartItem, WishlistItem, Order, OrderItem
from .serializers import (
    ProductSerializer, CartSerializer, CartItemSerializer,
    WishlistSerializer, OrderSerializer, RegisterSerializer
)

# ------------------- Helper function -------------------
def api_response(success=True, message="", data=None, status_code=200):
    return Response({
        "success": success,
        "message": message,
        "data": data,
        "status_code": status_code
    }, status=status_code)


# ------------------- REGISTER -------------------
class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        data = {
            "id": user.id,
            "username": user.username,
            "email": user.email
        }
        return api_response(True, "User registered successfully", data, status_code=201)


# ------------------- PRODUCT -------------------
class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    lookup_field = "slug"

    def get_permissions(self):
        if self.action in ["create", "update", "partial_update", "destroy"]:
            permission_classes = [permissions.IsAdminUser]
        else:
            permission_classes = [permissions.AllowAny]
        return [p() for p in permission_classes]

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        serializer = self.get_serializer(qs, many=True)
        return api_response(True, "Products retrieved", serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(True, "Product details retrieved", serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        return api_response(True, "Product created successfully", serializer.data, 201)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return api_response(True, "Product updated successfully", serializer.data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()
        return api_response(True, "Product deleted successfully", None, 204)


# ------------------- CART -------------------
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
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart, product=product, defaults={"qty": 0}
    )

    total_qty = cart_item.qty + qty
    if total_qty > product.inventory:
        cart_item.qty = product.inventory
        cart_item.save()
        return api_response(False, f"Only {product.inventory} items available",
                            {"product_id": product.id, "qty": cart_item.qty}, 400)

    cart_item.qty = total_qty
    cart_item.save()
    return api_response(True, "Product added to cart",
                        {"product_id": product.id, "qty": cart_item.qty})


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
    return api_response(True, "Cart item updated", {"qty": cart_item.qty})


# ------------------- WISHLIST -------------------
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def add_to_wishlist(request):
    product_id = request.data.get("product_id")
    wishlist_item, created = WishlistItem.objects.get_or_create(
        user=request.user, product_id=product_id
    )
    if created:
        return api_response(True, "Added to wishlist", {"product_id": product_id}, 201)
    return api_response(False, "Already in wishlist", {"product_id": product_id}, 400)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def view_wishlist(request):
    wishlist_items = WishlistItem.objects.filter(user=request.user)
    serializer = WishlistSerializer(wishlist_items, many=True)
    return api_response(True, "Wishlist retrieved successfully", serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def move_wishlist_to_cart(request):
    product_id = request.data.get("product_id")
    wishlist_item = get_object_or_404(WishlistItem, user=request.user, product_id=product_id)
    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart, product_id=product_id, defaults={"qty": 1}
    )
    if not created:
        cart_item.qty += 1
        cart_item.save()
    wishlist_item.delete()
    return api_response(True, "Moved to cart", {"product_id": product_id})


# ------------------- ORDER -------------------
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_order(request):
    cart = get_object_or_404(Cart, user=request.user)
    if not cart.items.exists():
        return api_response(False, "Cart is empty", None, 400)

    total = sum(item.product.price * item.qty for item in cart.items.select_related("product"))
    for item in cart.items.all():
        if item.qty > item.product.inventory:
            return api_response(False, f"Not enough inventory for {item.product.title}",
                                {"product_id": item.product.id, "available": item.product.inventory}, 400)

    order = Order.objects.create(user=request.user, total_amount=total, status="PENDING")
    for item in cart.items.all():
        OrderItem.objects.create(order=order, product=item.product,
                                 qty=item.qty, price_at_purchase=item.product.price)
        item.product.inventory -= item.qty
        item.product.save()
    cart.items.all().delete()

    return api_response(True, "Order created successfully", {"order_id": order.id}, 201)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return api_response(True, "Orders retrieved successfully", serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(True, "Order details retrieved", serializer.data)

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by("-created_at")

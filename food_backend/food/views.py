from rest_framework import viewsets, generics, permissions, status
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from django.shortcuts import render, get_object_or_404
from rest_framework.views import APIView
from .models import Product, Cart, CartItem, WishlistItem, Order, OrderItem
from .serializers import (
    ProductSerializer, CartSerializer, CartItemSerializer,
    WishlistSerializer, OrderSerializer, RegisterSerializer, UserSerializer
)
import razorpay
from django.views.decorators.csrf import csrf_exempt
import hmac, hashlib




client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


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
        data = {
            "id": user.id,
            "username": user.username,
            "email": user.email
        }
        return api_response(True, "User registered successfully", data, status_code=201)

class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return api_response(True,"User Profile",serializer.data,status_code=200)
    
       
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
        return api_response(True, "Products retrieved", serializer.data,200)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(True, "Product details retrieved", serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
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
    cart_item, _ = CartItem.objects.get_or_create(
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
                        {"product_id": product.id, "qty": cart_item.qty},200)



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
    return api_response(True, "Cart item updated", {"qty": cart_item.qty},200)



@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_cart_item(request, item_id):
    try:
        cart_item = CartItem.objects.get(id=item_id, cart__user=request.user)
        cart_item.delete()
        return api_response(True, "Item removed from cart successfully", None)
    except CartItem.DoesNotExist:
        return api_response(False, "Cart item not found", None, 404)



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
    return api_response(True, "Wishlist retrieved successfully", serializer.data,200)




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
    return api_response(True, "Moved to cart", {"product_id": product_id},200)




@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_wishlist_item(request, product_id):
    wishlist_item = get_object_or_404(WishlistItem, user=request.user, product_id=product_id)
    wishlist_item.delete()
    return api_response(True, "Wishlist item removed successfully", None,200)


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
            return api_response(
                False,
                f"Not enough inventory for {item.product.title}",
                {"product_id": item.product.id, "available": item.product.inventory},
                400
            )

    amount_paise = int(total * 100)
    razorpay_order = client.order.create({
        "amount": amount_paise,
        "currency": "INR",
        "payment_capture": "1"
    })

    order = Order.objects.create(
        user=request.user,
        total_amount=total,
        status="PENDING",
        razorpay_order_id=razorpay_order["id"]
    )

    for item in cart.items.all():
        OrderItem.objects.create(
            order=order,
            product=item.product,
            qty=item.qty,
            price_at_purchase=item.product.price
        )
        item.product.inventory -= item.qty
        item.product.save()
    cart.items.all().delete()

    return api_response(True, "Order created successfully", {
        "order_id": order.id,
        "razorpay_order_id": razorpay_order["id"],
        "amount": amount_paise,
        "currency": "INR",
        "key": settings.RAZORPAY_KEY_ID
    }, 201)
    
    
    

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel_order(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if order.status == "PAID":
        return api_response(False, "Cannot cancel a paid order", None, 400)

    if order.status == "CANCELLED":
        return api_response(False, "Order already cancelled", None, 400)

    order.status = "CANCELLED"
    order.save()


    for item in order.items.all():
        product = item.product
        product.inventory += item.qty
        product.save()

    return api_response(True, "Order cancelled successfully", {"order_id": order.id},200)



@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def verify_payment(request):
    data = request.data
    razorpay_order_id = data.get("razorpay_order_id")
    razorpay_payment_id = data.get("razorpay_payment_id")
    razorpay_signature = data.get("razorpay_signature")

    generated_signature = hmac.new(
        key=bytes(settings.RAZORPAY_KEY_SECRET, "utf-8"),
        msg=bytes(razorpay_order_id + "|" + razorpay_payment_id, "utf-8"),
        digestmod=hashlib.sha256
    ).hexdigest()

    if generated_signature == razorpay_signature:
        try:
            order = Order.objects.get(razorpay_order_id=razorpay_order_id) 
            order.razorpay_payment_id = razorpay_payment_id                
            order.status = "PAID"
            order.save()
            print(f"Payment verified for Order #{order.id}")
            return api_response(True, "Payment verified successfully", {"order_id": order.id})
        except Order.DoesNotExist:
            print("Order not found")
            return api_response(False, "Order not found", None, 404)
    else:
        print("Payment verification failed: signature mismatch")
        return api_response(False, "Payment verification failed", None, 400)


# ------------------- ORDER VIEWSET -------------------
class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by("-created_at")

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return api_response(True, "Orders retrieved successfully", serializer.data,200)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(True, "Order details retrieved", serializer.data)


def checkout_page(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    razorpay_order = client.order.create({
        "amount": int(order.total_amount * 100),
        "currency": "INR",
        "payment_capture": "1"
    })
    order.razorpay_order_id = razorpay_order["id"]
    order.save()
    
    
    
    context = {
        "razorpay_key": settings.RAZORPAY_KEY_ID,
        "amount": int(order.total_amount * 100),
        "order_id": order.id,
        "razorpay_order_id": razorpay_order["id"],
        "order_total": order.total_amount,
    }
    return render(request, "checkout.html", context)


from rest_framework import viewsets, generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.conf import settings
import stripe
from rest_framework import viewsets, permissions


from .models import Product, Cart, CartItem, WishlistItem, Order, OrderItem
from .serializers import ProductSerializer, CartSerializer, CartItemSerializer, WishlistSerializer, OrderSerializer, RegisterSerializer

# stripe.api_key = settings.STRIPE_SECRET_KEY

class RegisterView(generics.CreateAPIView):
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    lookup_field = "slug"

    # Only admin can create/update/delete
    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            permission_classes = [permissions.IsAdminUser]
        else:
            permission_classes = [permissions.AllowAny]  # Anyone can view products
        return [p() for p in permission_classes]

    def get_queryset(self):
        qs = super().get_queryset()
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(title__icontains=search)
        return qs

class CartView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CartSerializer

    def get_object(self):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        return cart

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_cart(request):
    product_id = request.data.get("product_id")
    qty = int(request.data.get("qty", 1))  # default = 1

    if not product_id:
        return Response({"error": "product_id is required"}, status=400)

    # Get product
    product = get_object_or_404(Product, pk=product_id)

    # Get or create cart
    cart, _ = Cart.objects.get_or_create(user=request.user)

    # Get or create cart item
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={"qty": 0}  # start from 0 to control qty
    )

    # Calculate total desired qty
    total_qty = cart_item.qty + qty

    # Check inventory
    if total_qty > product.inventory:
        cart_item.qty = product.inventory  # set max possible
        cart_item.save()
        return Response({
            "status": "max inventory reached",
            "product_id": product.id,
            "qty": cart_item.qty,
            "message": f"Only {product.inventory} items available."
        })

    # Normal case: add qty
    cart_item.qty = total_qty
    cart_item.save()

    return Response({
        "status": "added to cart",
        "product_id": product.id,
        "qty": cart_item.qty
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def update_cart_item(request, item_id):
    """
    Update the quantity of a cart item.
    If qty <= 0, the item is removed from the cart.
    """
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    qty = int(request.data.get("qty", cart_item.qty))

    if qty <= 0:
        cart_item.delete()
        return Response({"status": "deleted", "message": "Item removed from cart."})

    # Check against inventory
    if qty > cart_item.product.inventory:
        cart_item.qty = cart_item.product.inventory
        cart_item.save()
        return Response({
            "status": "max inventory reached",
            "qty": cart_item.qty,
            "message": f"Only {cart_item.product.inventory} items available."
        })

    # Normal case
    cart_item.qty = qty
    cart_item.save()
    return Response({"status": "updated", "qty": cart_item.qty})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_to_wishlist(request):
    product_id = request.data.get("product_id")
    # Try to get or create the wishlist item
    wishlist_item, created = WishlistItem.objects.get_or_create(
        user=request.user,
        product_id=product_id
    )
    if created:
        return Response({"status": "added"})
    else:
        return Response({"status": "already in wishlist"})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def view_wishlist(request):
    wishlist_items = WishlistItem.objects.filter(user=request.user)
    serializer = WishlistSerializer(wishlist_items, many=True)
    return Response(serializer.data)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def move_wishlist_to_cart(request):
    product_id = request.data.get("product_id")

    # 1️⃣ Check if product is in the wishlist
    wishlist_item = get_object_or_404(WishlistItem, user=request.user, product_id=product_id)

    # 2️⃣ Add to cart
    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product_id=product_id, defaults={"qty": 1})
    if not created:
        cart_item.qty += 1
        cart_item.save()

    # 3️⃣ Remove from wishlist
    wishlist_item.delete()

    return Response({"status": "moved to cart", "product_id": product_id})

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_order(request):
    cart = get_object_or_404(Cart, user=request.user)
    if not cart.items.exists():
        return Response({"error": "Cart is empty"}, status=400)

    # Calculate total amount
    total = sum(item.product.price * item.qty for item in cart.items.select_related("product"))

    # Check inventory before creating order
    for item in cart.items.all():
        if item.qty > item.product.inventory:
            return Response({
                "error": f"Not enough inventory for {item.product.title}"
            }, status=400)

    # Create order
    order = Order.objects.create(user=request.user, total_amount=total, status="PENDING")

    # Create order items and reduce inventory
    for item in cart.items.all():
        OrderItem.objects.create(
            order=order,
            product=item.product,
            qty=item.qty,
            price_at_purchase=item.product.price
        )
        # Reduce inventory
        item.product.inventory -= item.qty
        item.product.save()

    # Clear cart
    cart.items.all().delete()

    return Response({"status": "order created", "order_id": order.id})



# @api_view(['POST'])
# @permission_classes([IsAuthenticated])
# def create_payment_intent(request):
#     cart, _ = Cart.objects.get_or_create(user=request.user)
#     total = sum(item.product.price * item.qty for item in cart.items.select_related("product"))
#     amount_cents = int(total * 100)
#     intent = stripe.PaymentIntent.create(
#         amount=amount_cents,
#         currency="usd",
#         metadata={"user_id": str(request.user.id)}
#     )
#     order = Order.objects.create(user=request.user, total_amount=total, stripe_payment_intent=intent.id)
#     for item in cart.items.all():
#         OrderItem.objects.create(order=order, product=item.product, qty=item.qty, price_at_purchase=item.product.price)
#     return Response({"client_secret": intent.client_secret, "order_id": order.id})

# @api_view(['POST'])
# @permission_classes([IsAuthenticated])
# def confirm_payment(request):
#     order_id = request.data.get("order_id")
#     order = get_object_or_404(Order, pk=order_id, user=request.user)
#     intent_id = order.stripe_payment_intent
#     intent = stripe.PaymentIntent.retrieve(intent_id)
#     if intent.status == "succeeded":
#         order.status = "PAID"
#         order.save()
#         cart = Cart.objects.get(user=request.user)
#         cart.items.all().delete()
#         return Response({"status":"paid"})
#     return Response({"status": intent.status}, status=400)

class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by("-created_at")

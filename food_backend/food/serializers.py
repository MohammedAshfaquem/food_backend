from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Product, CartItem, Cart, WishlistItem, Order, OrderItem
import re

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ("id", "title", "slug", "description", "price", "inventory",
                  "image", "rating", "in_stock", "created_at")

class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True)
    class Meta:
        model = CartItem
        fields = ("id", "product", "product_id", "qty")

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    class Meta:
        model = Cart
        fields = ("id", "items")

class WishlistSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True)
    class Meta:
        model = WishlistItem
        fields = ("id", "product", "product_id", "added_at")

class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = ("id", "product", "qty", "price_at_purchase")

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ("id", "created_at", "status", "total_amount",
                  "stripe_payment_intent", "items")
        read_only_fields = ("created_at", "total_amount", "status")

class UserSerializer(serializers.ModelSerializer):
    cart = CartSerializer(read_only=True)
    orders = OrderSerializer(many=True, read_only=True)
    wishlist = WishlistSerializer(source="wishlistitem_set", many=True, read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "cart", "orders", "wishlist")

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    email = serializers.CharField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password']

    def validate_email(self, value):
        email_regex = r'^[a-zA-Z0-9]+[a-zA-Z0-9._+-]*@[a-zA-Z0-9-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, value):
            raise serializers.ValidationError("Enter a valid email address")
        return value

    def validate_password(self, value):
        if not any(c.isdigit() for c in value):
            raise serializers.ValidationError("Password must contain at least one number")
        if not any(c.isalpha() for c in value):
            raise serializers.ValidationError("Password must contain at least one letter")
        return value

    def create(self, validated_data):
        user = User(
            username=validated_data['username'],
            email=validated_data['email']
        )
        user.set_password(validated_data['password'])
        user.save()
        return user

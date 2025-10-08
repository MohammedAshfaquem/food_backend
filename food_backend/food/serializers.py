from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Product, CartItem, Cart, WishlistItem, Order, OrderItem
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
import re
from django.utils.text import slugify


class ProductSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(required=True)

    class Meta:
        model = Product
        fields = (
            "id", "title", "slug", "description", "price",
            "inventory", "image", "rating", "in_stock", "created_at"
        )
        read_only_fields = ("slug", "in_stock", "created_at")

    def create(self, validated_data):
        validated_data["slug"] = slugify(validated_data.get("title", ""))
        return super().create(validated_data)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if instance.image:
            data["image"] = request.build_absolute_uri(instance.image.url) if request else instance.image.url
        return data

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
        fields = ["id", "product", "qty", "price",'rating']


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "created_at", "status",
            "name", "email", "phone",
            "address", "city", "state", "pincode",
            "total_amount", "items",
            "razorpay_order_id", "razorpay_payment_id"
        ]
        read_only_fields = ("created_at", "total_amount", "status",
                            "razorpay_order_id", "razorpay_payment_id")



class UserSerializer(serializers.ModelSerializer):
    cart = CartSerializer(read_only=True)
    orders = OrderSerializer(many=True, read_only=True)
    wishlist = WishlistSerializer(source="wishlistitem_set", many=True, read_only=True)
    isBlock = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "email", "cart", "orders", "wishlist", "isBlock")

    def get_isBlock(self, obj):
        return not obj.is_active


class AdminUserSerializer(serializers.ModelSerializer):
    cart = CartSerializer(read_only=True)
    wishlist = WishlistSerializer(many=True, read_only=True)  # use related_name if set
    orders = OrderSerializer(many=True, read_only=True)       # no source needed
    isBlock = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "is_staff",
            "is_active",
            "isBlock",
            "cart",
            "wishlist",
            "orders",
        ]

    def get_isBlock(self, obj):
        return not obj.is_active



class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=4)
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password']

    def validate_email(self, value):
        email_regex = r'^[a-zA-Z0-9]+[a-zA-Z0-9._+-]*@[a-zA-Z0-9-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, value):
            raise serializers.ValidationError("Enter a valid email address")
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email is already registered")
        return value

    def validate_password(self, value):
        if not any(c.isdigit() for c in value):
            raise serializers.ValidationError("Password must contain at least one number")
        if not any(c.isalpha() for c in value):
            raise serializers.ValidationError("Password must contain at least one letter")
        return value

    def create(self, validated_data):
        user = User(username=validated_data['username'], email=validated_data['email'])
        user.set_password(validated_data['password'])
        user.save()
        return user


class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user

        if not user.is_active:
            raise serializers.ValidationError(
                {"detail": "Your account has been blocked. Please contact admin."}
            )

        data.update({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_staff": user.is_staff,
            "is_superuser": user.is_superuser
        })

        return data


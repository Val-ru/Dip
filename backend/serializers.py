from rest_framework import serializers
from .models import ProductInfo, Order, Contact, OrderItem, Shop, User, ProductImage


class ProductInfoSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    shop_name = serializers.CharField(source='shop.name', read_only=True)

    class Meta:
        model = ProductInfo
        fields = ('id', 'product', 'product_name', 'shop', 'shop_name', 'quantity', 'price', 'price_rrc')


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product_info.product.name', read_only=True)
    shop_name = serializers.CharField(source='shop.name', read_only=True)
    price = serializers.DecimalField(source='product_info.price', max_digits=10, decimal_places=2, read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ('id', 'product_info', 'shop', 'product_name', 'shop_name', 'quantity', 'price', 'total_price')
        read_only_fields = ('product_info', 'shop')

    def get_total_price(self, obj):
        return obj.total_price


class BasketSerializer(serializers.ModelSerializer):
    """Сериализатор для корзины"""
    items = OrderItemSerializer(many=True, read_only=True, source='ordered_items')
    total_price = serializers.SerializerMethodField()
    total_items = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Order
        fields = ('id', 'status', 'status_display', 'dt', 'items', 'total_price', 'total_items')

    def get_total_price(self, obj):
        return sum(item.total_price for item in obj.ordered_items.all())

    def get_total_items(self, obj):
        return sum(item.quantity for item in obj.ordered_items.all())


class AddToBasketSerializer(serializers.Serializer):
    """Сериализатор для добавления товара в корзину"""
    product_info_id = serializers.IntegerField(
        help_text='ID товара (из списка товаров)'
    )
    shop_id = serializers.IntegerField(
        help_text='ID магазина'
    )
    quantity = serializers.IntegerField(
        min_value=1,
        help_text='ID магазина'
    )

    def validate_product_info_id(self, value):
        if not ProductInfo.objects.filter(id=value).exists():
            raise serializers.ValidationError('Товар не найден')
        return value

    def validate_shop_id(self, value):
        if not Shop.objects.filter(id=value).exists():
            raise serializers.ValidationError('Магазин не найден')
        return value


class CheckoutSerializer(serializers.Serializer):
    """Сериализатор для оформления заказа"""
    contact_id = serializers.IntegerField(
        help_text='Id контакта (адреса доставки)'
    )

    def validate_contact_id(self, value):
        user = self.context['request'].user
        if not Contact.objects.filter(id=value, user=user).exists():
            raise serializers.ValidationError('Контакт не найден или не принадлежит Вам')
        return value


class OrderHistorySerializer(serializers.ModelSerializer):
    """Сериализатор для истории заказов"""
    items = OrderItemSerializer(many=True, read_only=True, source='ordered_items')
    total_price = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    contact_phone = serializers.SerializerMethodField()
    contact_address = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ('id', 'dt', 'status', 'status_display', 'items', 'total_price',
                  'contact_phone', 'contact_address')

    def get_total_price(self, obj):
        return sum(item.total_price for item in obj.ordered_items.all())

    def get_contact_phone(self, obj):
        """comm"""
        if obj.contact:
            return obj.contact.phone
        return None

    def get_contact_address(self, obj):
        """Полный адрес из полей контакта"""
        if not obj.contact:
            return None

        # Базовый адрес: город, улица, дом
        address = f'{obj.contact.city}, ул. {obj.contact.street}, д. {obj.contact.house}'

        # Добавляем корпус, если он есть
        if obj.contact.structure:
            address += f', корп. {obj.contact.structure}'

        # Добавляем строение, если оно есть
        if obj.contact.building:
            address += f', стр. {obj.contact.building}'

        # Добавляем квартиру, если она есть
        if obj.contact.apartment:
            address += f', кв. {obj.contact.apartment}'

        return address



class UpdateBasketItemSerializer(serializers.Serializer):
    """Сериализатор для обновления количества товара"""
    quantity = serializers.IntegerField(min_value=1)

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError('Количество должно быть положительным')
        return value


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ('id', 'user', 'dt', 'status')

class BaseContactSerializer(serializers.ModelSerializer):
    """Базовый сериализатор с общей валидацией для всех контактов"""

    def validate_phone(self, value):
        """Валидация телефона"""
        if not value:
            raise serializers.ValidationError('Номер телефона обязателен')

        # Простая проверка на лишние нецифровые символы (используется генератор списка) и на длину
        digits = ''.join([char for char in value if char.isdigit()])
        if len(digits) < 10:
            raise serializers.ValidationError(
                'Номер телефона должен содержать минимум 10 цифр'
            )
        return value

    def validate_city(self, value):
        """Валидация на наличие города"""
        if not value:
            raise serializers.ValidationError('Город обязателен')
        return value

    def validate_street(self, value):
        """Валидация на наличие улицы"""
        if not value:
            raise serializers.ValidationError('Улица обязательна')
        return value

    def validate_house(self, value):
        """Валидация на наличие номера дома"""
        if not value:
            raise serializers.ValidationError('Номер дома обязателен')
        return value


class ContactSerializer(BaseContactSerializer):
    """Сериализатор для просмотра и обновления контактов"""

    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Contact
        fields = (
            'id', 'type', 'type_display', 'user', 'city', 'phone',
            'street', 'house', 'structure', 'building', 'apartment'
        )
        read_only_fields = ('id', 'user')


class ContactCreateSerializer(BaseContactSerializer):
    """Сериализатор для создания контакта"""

    class Meta:
        model = Contact
        fields = (
            'id', 'type', 'city', 'phone', 'street', 'house',
            'structure', 'building', 'apartment'
        )

    def create(self, validated_data):
        """Автоматически добавляем текущего пользователя"""
        request = self.context.get('request')
        validated_data['user'] = request.user
        return super().create(validated_data)


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Простой сериализатор для регистрации пользователя"""

    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
        help_text='Пароль (минимум 8 символов)'
    )
    password2 = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
        help_text='Подтверждение пароля'
    )

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'type', 'password', 'password2')
        help_text = {
            'username': 'Имя пользователя (уникальное)',
            'email': 'Email адрес',
            'type': 'Тип пользователя: consumer (покупатель) shop (магазин)',
        }

    def validate(self, attrs):
        """Проверка совпадения паролей"""
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError({'password': 'Пароли не совпадают'})
        return attrs

    def create(self, validated_data):
        """Создание пользователя"""
        # Удалим подтверждение пароля
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        return user


class AvatarSerializer(serializers.ModelSerializer):
    """Сериализатор для загрузки аватара"""

    class Meta:
        model = User
        fields = ('avatar',)

    def update(self, instance, validated_data):
        instance.avatar = validated_data.get('avatar', instance.avatar)
        instance.save()
        return instance


class UserProfileSerializer(serializers.ModelSerializer):
    """Сериализатор для профиля пользователя с аватарами"""
    avatar_small = serializers.SerializerMethodField()
    avatar_medium = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'type', 'avatar_small', 'avatar_medium')

    def get_avatar_small(self, obj):
        if obj.avatar:

            # тут easy-thumbnail сам создаст миниатюру
            return obj.avatar['avatar_small'].url
        return None

    def get_avatar_medium(self, obj):
        if obj.avatar:
            return obj.avatar['avatar_medium'].url
        return None


class ProductImageSerializer(serializers.ModelSerializer):
    """Сериализатор для изображений товара"""
    thumbnail = serializers.SerializerMethodField()
    detail = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ('id', 'image', 'thumbnail', 'detail', 'is_main', 'order', 'created_at')
        read_only_fields = ('id', 'created_at')

    def get_thumbnail(self, obj):
        if obj.image:
            return obj.image['product_thumb'].url
        return None

    def get_detail(self, obj):
        if obj.image:
            return obj.image['product_detail'].url
        return None


class ProductInfoDetailSerializer(ProductInfoSerializer):
    """Расширенный сериализатор товара с изображениями"""
    images = ProductImageSerializer(many=True, read_only=True)

    class Meta(ProductInfoSerializer.Meta):
        fields = ProductInfoSerializer.Meta.fields + ('images',)
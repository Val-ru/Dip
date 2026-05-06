import datetime
import random
from crypt import methods

import yaml
from django.contrib.auth import authenticate, login
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction

from django.shortcuts import render, redirect, get_object_or_404
from rest_framework import status, generics, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.generics import ListAPIView
from rest_framework.status import HTTP_404_NOT_FOUND, HTTP_400_BAD_REQUEST
from rest_framework.views import APIView
from django.http import HttpResponse, JsonResponse, Http404
from rest_framework.viewsets import ModelViewSet
from yaml import Loader, SafeLoader, serialize

from backend.forms import SignUpForm, LoginForm
from backend.models import User, UserManager, Shop, Category, Product, ProductInfo, Parameter, ProductParameter, \
    Contact, Order, OrderItem
from backend.serializers import ProductInfoSerializer, BasketSerializer, OrderSerializer, ContactSerializer, \
    AddToBasketSerializer, UpdateBasketItemSerializer, CheckoutSerializer, OrderHistorySerializer, \
    ContactCreateSerializer


class SupplierUpdate(APIView):

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'Status': False, 'Error': 'Log in required'}, status=403)

        if request.user.type != 'shop':
            return JsonResponse({'Status': False, 'Error': 'Только для магазинов'}, status=403)

        try:
            with open('shop1.yaml', 'r') as f:
                data = yaml.safe_load(f)

        except yaml.YAMLError as e:
            return JsonResponse({'Status': False, 'Error': f'Ошибка парсинга YAML: {e}'})

        else:
            shop, _ = Shop.objects.get_or_create(name=data['shop'], user_id=request.user.id)

            for category in data['categories']:
                category_object, _ = Category.objects.get_or_create(id=category['id'], name=category['name'])
                category_object.shops.add(shop.id)
                category_object.save()
            ProductInfo.objects.filter(shop_id=shop.id).delete()

            for item in data['goods']:
                product, _ = Product.objects.get_or_create(name=item['name'], category_id=item['category'])
                product_info = ProductInfo.objects.create(
                    product_id=product.id,
                    name=item['name'],
                    price=item['price'],
                    price_rrc=item['price_rrc'],
                    quantity=item['quantity'],
                    shop_id=shop.id)

                for name, value in item['parameters'].items():
                    parameter_object, _ = Parameter.objects.get_or_create(name=name)
                    ProductParameter.objects.create(product_info_id=product_info.id,
                                                    parameter_id=parameter_object.id,
                                                    value=value)
            return JsonResponse({'Status': True})

        return JsonResponse({'Status': False, 'Errors': 'Не указаны все необходимые аргументы'})


def registration(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password1')

            user = authenticate(username=username, password=password)
            login(request, user)
            return redirect('/')

    else:
        form = UserCreationForm()
    return render(request, 'signup.html', {'form': form})

def login_view(request):
    form = LoginForm(data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                return redirect('/')
    return render(request, 'login.html', {'form': form})


class ProductPagination(PageNumberPagination):
    page_size = 20


class ProductListView(ListAPIView):

    serializer_class = ProductInfoSerializer
    pagination_class = ProductPagination
    
    def get_queryset(self):
        queryset = ProductInfo.objects.select_related('product', 'shop', 'product__category')

        shop_id = self.request.query_params.get('shop_id')
        category_id = self.request.query_params.get('category_id')

        if shop_id:
            queryset = queryset.filter(shop_id=shop_id)

        if category_id:
            queryset = queryset.filter(product__category_id=category_id)

        return queryset

# Получить продукт по id
def product_view(request, id):
    try:
        data = ProductInfo.objects.get(id=id)
    except ProductInfo.DoesNotExist:
        raise Http404('Товар не найден')

    return render(request, 'detailview.html', {'data': data})


class ProductSearchViewSet(ModelViewSet):

    serializer_class = ProductInfoSerializer
    queryset = ProductInfo.objects.select_related('product', 'product__category', 'shop')

    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['product__name', 'product__category__name', 'shop__name']
    ordering_fields = ['price', 'quantity']


class OrderViewSet(viewsets.ModelViewSet):
    """ViewSet для заказов и корзины"""
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """"Пользователь увидит только свои заказы (фильтрация по пользователю)"""
        return Order.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == 'basket':
            return BasketSerializer
        if self.action == 'add_to_basket':
            return AddToBasketSerializer
        if self.action == 'update_basket_item':
            return UpdateBasketItemSerializer
        if self.action == 'checkout':
            return CheckoutSerializer
        if self.action == 'order_history':
            return OrderHistorySerializer
        return BasketSerializer

    def get_basket(self):
        """Получить или создать корзину текущего пользователя"""
        basket, created = Order.objects.get_or_create(
            user=self.request.user,
            status='basket',
            defaults={'contact': None}
        )
        return basket


    @action(detail=False, methods=['get'], url_path='basket')
    def basket(self, request):
        """Просмотр корзины"""
        basket = self.get_basket()
        serializer = BasketSerializer(basket)
        return Response(serializer.data)


    @action(detail=False, methods=['post'], url_path='basket/add')
    def add_to_basket(self, request):
        """Добавление товара в корзину"""
        serializer = AddToBasketSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        basket = self.get_basket()

        product_info_id = serializer.validated_data['product_info_id']
        shop_id = serializer.validated_data['shop_id']
        quantity = serializer.validated_data['quantity']

        # Ищем или создаем позицию
        order_item, created = OrderItem.objects.get_or_create(
            order=basket,
            product_info_id=product_info_id,
            shop_id=shop_id,
            defaults={'quantity': quantity}
        )
        # Если позиция уже есть - увеличиваем количество
        if not created:
            order_item.quantity += quantity
            order_item.save()

        return Response(
            BasketSerializer(basket).data,
            status=status.HTTP_200_OK
        )


    @action(detail=False, methods=['patch'], url_path='basket/item/(?P<item_id>[^/.]+)')
    def update_basket_item(self, request, item_id=None):
        """Обновление количества товара в корзине"""
        basket = self.get_basket()
        order_item = get_object_or_404(
            OrderItem,
            id=item_id,
            order=basket
        )

        serializer = UpdateBasketItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_item.quantity = serializer.validated_data['quantity']
        order_item.save()

        return Response(BasketSerializer(basket).data)


    @action(detail=False, methods=['delete'], url_path='basket/item/(?P<item_id>[^/.]+)/remove')
    def remove_basket_item(self, request, item_id=None):
        """Удаление товара из корзины"""
        basket = self.get_basket()
        order_item = get_object_or_404(
            OrderItem,
            id=item_id,
            order=basket
        )
        order_item.delete()
        return Response(BasketSerializer(basket).data)

    @action(detail=False, methods=['post'], url_path='basket/checkout')
    def checkout(self, request):
        """Оформление заказа (превращаем корзину в заказ)"""
        basket = self.get_basket()

        # Проверяем, что корзина не пуста
        if not basket.ordered_items.exists():
            return Response(
                {'error': 'Нельзя оформить пустую корзину'},
                status=status.HTTP_400_BAD_REQUEST
            )
        serializer = CheckoutSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)

        # Обновляем заказ: меняем статус на "new" и добавляем контакт
        with transaction.atomic():
            basket.status = 'new'
            basket.contact_id = serializer.validated_data['contact_id']
            basket.save()

        return Response(
            {
                'message': 'Заказ успешно оформлен',
                'order_id': basket.id,
                'status': basket.get_status_display()
            },
            status=status.HTTP_200_OK
        )


    @action(detail=False, methods=['get'], url_path='history')
    def order_history(self, request):
        """История заказов"""
        all_orders = Order.objects.filter(user=request.user)

        completed_orders = all_orders.exclude(status='basket')

        sorted_orders = completed_orders.order_by('-dt')

        serializer = OrderHistorySerializer(sorted_orders, many=True)

        return Response(serializer.data)


class ConfirmOrderView(generics.CreateAPIView):

    queryset = Order.objects.all()
    serializer_class = OrderSerializer

    def create(self, request, *args, **kwargs):
        order_data = request.data

        serializer = self.serializer_class(data=order_data)
        if serializer.is_valid():
            order = serializer.save()
            return Response(order_data, status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class OrderListView(ListAPIView):
    serializer_class = OrderSerializer

    def get_queryset(self):

        queryset = Order.objects.select_related('user', 'contact')
        user_id = self.request.query_params.get('user_id')

        if user_id:
            queryset = queryset.filter(user_id=user_id)
        return queryset


class ContactViewSet(viewsets.ModelViewSet):
    """ViewSet для управления контактами пользователя"""
    """ModelViewSet из коробки предоставляет:
    - list()            GET /contacts/
    - create()          POST /contacts/
    - retrieve()        GET /contacts/{id}/
    - update()          PUT /contacts/{id}/
    - partial_update()  PATCH /contacts/{id}/
    - destroy()         DELETE /contacts/{id}/
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ContactSerializer

    def get_queryset(self):
        """Пользователь видит только свои контакты (фильтрация по пользователю)"""
        return Contact.objects.filter(user=self.request.user)


    def get_serializer_class(self):
        """Для создания используем специальный сериализатор"""
        if self.action == 'create':
            return ContactCreateSerializer
        return ContactSerializer

    def get_serializer_context(self):
        """Передаём request в контекст для создания контакта"""
        context = super().get_serializer_context()
        context.update({'request': self.request})
        return context

    def perform_create(self, serializer):
        """При создании автоматически подставляем текущего пользователя"""
        serializer.save(user=self.request.user)

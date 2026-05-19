import secrets
import yaml

from django.db import transaction
from django.conf import settings
from social_django.utils import load_strategy, load_backend

from django.shortcuts import render, redirect, get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status, generics, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.generics import ListAPIView
from rest_framework.throttling import UserRateThrottle
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView
from django.http import HttpResponse, JsonResponse, Http404
from rest_framework.viewsets import ModelViewSet
from rest_framework_simplejwt.tokens import RefreshToken

from backend.models import User, Shop, Category, Product, ProductInfo, Parameter, ProductParameter, \
    Contact, Order, OrderItem
from backend.serializers import ProductInfoSerializer, BasketSerializer, OrderSerializer, ContactSerializer, \
    AddToBasketSerializer, UpdateBasketItemSerializer, CheckoutSerializer, OrderHistorySerializer, \
    ContactCreateSerializer, UserRegistrationSerializer, AvatarSerializer, UserProfileSerializer, ProductImageSerializer, \
    ProductInfoDetailSerializer

from .tasks import send_welcome_email_task, process_supplier_yaml_task
from .throttling import RegisterThrottle, SupplierUpdateThrottle, CheckoutThrottle, BasketThrottle, \
    ProductListViewThrottle


class RegisterView(generics.CreateAPIView):
    """View для регистрации нового пользователя"""

    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [RegisterThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()

            # Асинхронная отправка письма
            send_welcome_email_task.delay(user.id)

            return Response({
                'status': 'success',
                'message': 'Пользователь успешно зарегистрирован',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'type': user.type,
                }
            }, status=status.HTTP_201_CREATED)
        return Response({
            'status': 'error',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class SupplierUpdate(APIView):
    """API для загрузки прайс-листа поставщика (магазина)"""
    permission_classes = [IsAuthenticated]
    throttle_classes = [SupplierUpdateThrottle]

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'Status': False, 'Error': 'Log in required'}, status=403)

        if request.user.type != 'shop':
            return JsonResponse({'Status': False, 'Error': 'Только для магазинов'}, status=403)

        if 'file' not in request.FILES:
            return JsonResponse({'Status': False, 'Error': 'Файл не загружен'}, status=400)

        yaml_file = request.FILES['file']

        try:
            yaml_content = yaml_file.read().decode('utf-8')

        except UnicodeDecodeError:
            return JsonResponse({'Status': False, 'Error': 'Файл должен быть в кодировке UTF-8'}, status=400)

        # Запускаем асинхронную обработку
        process_supplier_yaml_task.delay(
            request.user.id,
            yaml_content,
            yaml_file.name
        )

        return JsonResponse({'Status': True, 'Message': 'Файл отправлен в обработку'})


class ProductPagination(PageNumberPagination):
    page_size = 20


class ProductListView(ListAPIView):
    """Список товаров"""
    serializer_class = ProductInfoSerializer
    pagination_class = ProductPagination
    throttle_classes = [ProductListViewThrottle]
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = ProductInfo.objects.select_related('product', 'shop', 'product__category')

        shop_id = self.request.query_params.get('shop_id')
        category_id = self.request.query_params.get('category_id')

        if shop_id:
            queryset = queryset.filter(shop_id=shop_id)

        if category_id:
            queryset = queryset.filter(product__category_id=category_id)

        return queryset


class ProductSearchViewSet(ModelViewSet):

    serializer_class = ProductInfoSerializer
    queryset = ProductInfo.objects.select_related('product', 'product__category', 'shop')

    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['product__name', 'product__category__name', 'shop__name']
    ordering_fields = ['price', 'quantity']


class OrderViewSet(viewsets.ModelViewSet):
    """ViewSet для заказов и корзины"""
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        """Разные троттлинги для определенных действий"""

        if self.action == 'checkout':
            self.throttle_classes = [CheckoutThrottle]
        elif self.action in ['add_to_basket', 'update_basket_item', 'remove_basket_item']:
            self.throttle_classes = [BasketThrottle]
        else:
            self.throttle_classes = [UserRateThrottle]
        return super().get_throttles()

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

    @extend_schema(
        summary='Просмотр корзины',
        description='Возвращает содержимое корзины текущего пользователя',
        responses={200: BasketSerializer, 401: 'Не авторизован'},
        tags=['Корзина']
    )

    @action(detail=False, methods=['get'], url_path='basket')
    def basket(self, request):
        """Просмотр корзины"""
        basket = self.get_basket()
        serializer = BasketSerializer(basket)
        return Response(serializer.data)

    @extend_schema(
        summary='Добавление товара в корзину',
        description='Добавляет указанное количество товара в корзину текущего пользователя',
        request=AddToBasketSerializer,
        responses={200: BasketSerializer, 400: 'Ошибка валидации', 401: 'Не авторизован'},
        tags=['Корзина']
    )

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


    @extend_schema(
        summary='Оформление заказа',
        description='Превращает корзину в заказ. Требуется ID контакта.',
        request=CheckoutSerializer,
        responses={
            200: {'message': 'Заказ успешно оформлен', 'order_id': 1, 'status': 'Новый'},
            400: 'Корзина пуста или ошибка валидации',
            401: 'Не авторизован'},
        tags=['Заказы']
    )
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

    def create(self, request, *args, **kwargs):
        """Создание заказа напрямую (для админов)"""
        serializer = OrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class OrderListView(ListAPIView):
    """Получение списка заказов ЛЮБОГО пользователя с фильтрацией"""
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


class AvatarUploadView(APIView):
    """Загрузка аватара пользователя"""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AvatarSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Аватар загружен',
                'data': serializer.data
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(APIView):
    """Получение профиля пользователя с аватарами"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)


class ProductImageUploadView(generics.CreateAPIView):
    """Загрузка изображения для товара"""
    serializer_class = ProductImageSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        product_info_id = self.request.data.get('product_info_id')
        if not product_info_id:
            raise ValidationError('Необходимо указать product_info_id')

        product_info = get_object_or_404(ProductInfo, id=product_info_id)
        serializer.save(product_info=product_info)


class ProductDetailView(generics.RetrieveAPIView):
    """Детальный просмотр товара с изображениями"""
    queryset = ProductInfo.objects.select_related('product', 'shop')
    serializer_class =  ProductInfoDetailSerializer
    permission_classes = [AllowAny]


# class SocialAuthRedirectView(APIView):
#     """URl для начала процесса авторизации. Возвращает URL для редиректа на платформу (в данном случае Github)"""
#
#     permission_classes = [AllowAny]
#     def get(self, request, provider):
#         if provider == 'google-oauth2':
#             client_id = settings.SOCIAL_AUTH_GOOGLE_OAUTH2_KEY
#             redirect_uri = 'http://localhost:8000/complete/google-oauth2/'
#             state = secrets.token_urlsafe(16)
#             request.session['oauth_state'] = state
#             request.session.save()
#
#             auth_url = (
#                 f'https://accounts.google.com/o/oauth2/v2/auth'
#                 f'?client_id={client_id}'
#                 f'&redirect_uri={redirect_uri}'
#                 f'&response_type=code'
#                 f'&scope=email profile'
#                 f'&state={state}'
#             )
#             return Response({'authorization_url': auth_url})
#         return Response({'error': 'Provider not supported'}, status=404)
#
#
#     # def get(self, request, provider):
#     #     """GET /api/auth/social/login/github/ . Возвращает URL для редиректа"""
#     #
#     #     if provider == 'github':
#     #         client_id = settings.SOCIAL_AUTH_GITHUB_KEY
#     #         redirect_uri = 'http://localhost:8000/complete/github/'
#     #
#     #         # Генерируем случайный state для защиты от CSRF
#     #         state = secrets.token_urlsafe(16)
#     #         # Сохраняем state в сессии для послудующей проверки
#     #         request.session['oauth_state'] = state
#     #         request.session.save()
#     #
#     #         auth_url = (
#     #             f'https://github.com/login/oauth/authorize'
#     #             f'?client_id={client_id}'
#     #             f'&redirect_uri={redirect_uri}'
#     #             f'&state={state}'
#     #         )
#     #
#     #         return Response({'authorization_url': auth_url})
#     #
#
#
# class SocialAuthCompleteView(APIView):
#     """URL для обработки обратного вызова (callback) от платформы. Обменивает 'code' на JWT токен"""
#     permission_classes = [AllowAny]
#
#
#     def get(self, request, provider):
#         """GET /complete/<provider>/"""
#         code = request.GET.get('code')
#         state = request.GET.get('state')
#
#         if not code:
#             return Response({'error': 'Code parameter missing'}, status=status.HTTP_400_BAD_REQUEST)
#
#         # Проверяем state
#         # saved_state = request.session.get('oauth_state')
#         # if not state or state != saved_state:
#         #     return Response({'error': 'Invalid state parameter'}, status=400)
#         if provider == 'google-oauth2':
#             redirect_uri = 'http://localhost:8000/complete/google-oauth2/'
#         elif provider == 'github':
#             redirect_uri = 'http://localhost:8000/complete/github/'
#         else:
#             return Response({'error': 'Unsupported provider'}, status=400)
#
#         # Загружаем бэкенд в ручную
#         strategy = load_strategy()
#         backend = load_backend(strategy=strategy, name=provider, redirect_uri=redirect_uri)
#
#         try:
#             # Обмениваем code на access_token через API платформы и получаем пользователя
#             user = backend.do_auth(code)
#
#             if user and user.is_active:
#                 # Если пользователь есть и активен, генерируем JWT токены
#                 refresh = RefreshToken.for_user(user)
#                 return Response({
#                     'refresh': str(refresh),
#                     'access': str(refresh.access_token),
#                     'user': {
#                         'id': user.id,
#                         'username': user.username,
#                         'email': user.email,
#                     }
#                 })
#
#             return Response({'error': 'Authentication failed'}, status=status.HTTP_400_BAD_REQUEST)
#         except Exception as e:
#             return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class GetJWTByUserIdView(APIView):
    """Получить JWT токен по ID пользователя (без авторизации)"""
    permission_classes = [AllowAny]  # ← важно!

    def get(self, request):
        user_id = request.query_params.get('user_id')
        if not user_id:
            return Response({'error': 'user_id required'}, status=400)

        user = get_object_or_404(User, id=user_id)
        refresh = RefreshToken.for_user(user)
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
            }
        })


class RollbarTestView(APIView):
    """Тестовый api для проверки работы Rollbar. Вызывает исключение, которое должно отправится в Rollbar"""
    permission_classes = [AllowAny]

    def get(self, request):
        # Намерено вызываем исключение
        raise Exception('Тестовое исключение для Rollbar!')
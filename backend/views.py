import datetime
import random
import yaml
from django.contrib.auth import authenticate, login
from django.contrib.auth.forms import UserCreationForm

from django.shortcuts import render, redirect, get_object_or_404
from rest_framework import status, generics
from rest_framework.filters import SearchFilter, OrderingFilter
from rest_framework.response import Response
from rest_framework.generics import ListAPIView
from rest_framework.status import HTTP_404_NOT_FOUND, HTTP_400_BAD_REQUEST
from rest_framework.views import APIView
from django.http import HttpResponse, JsonResponse
from rest_framework.viewsets import ModelViewSet
from yaml import Loader, SafeLoader, serialize

from backend.forms import SignUpForm, LoginForm
from backend.models import User, UserManager, Shop, Category, Product, ProductInfo, Parameter, ProductParameter, \
    Contact, Order, OrderItem, Basket
from backend.serializers import ProductInfoSerializer, BasketSerializer, OrderSerializer, ContactSerializer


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
                    external_id=item['id'],
                    model=item['model'],
                    price=item['[price'],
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

class ProductListView(ListAPIView):

    serializer_class = ProductInfoSerializer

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
        raise ValueError('Товар не найден')

    return render(request, 'detailview.html', {'data': data})


class ProductSearchViewSet(ModelViewSet):

    serializer_class = ProductInfoSerializer
    queryset = ProductInfo.objects.select_related('product', 'product__category', 'price')

    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['product', 'product__category']
    ordering_fields = ['price']


class BasketListView(ListAPIView):

    serializer_class = BasketSerializer

    def get_queryset(self):
        queryset = Basket.objects.select_related('product', 'shop', 'user')

        product_id = self.request.query_params.get('product_id')
        shop_id = self.request.query_params.get('shop_id')

        if product_id:
            queryset = queryset.filter(product_id=product_id)
        if shop_id:
            queryset = queryset.filter(shop_id=shop_id)

        return queryset

    # def add(self, product, quantity=1, update_quantity=False):
    #     queryset = OrderItem.objects.select_related('product', 'shop')
    #
    #     product_id = self.request.query_params.get('product_id')
    #     if product_id:
    #
    #
    # def get_basket(self):
    #     queryset = OrderItem.objects.select_related('')

    def post(self, request):
        serializer = BasketSerializer(data=request.data)
        if serializer.is_valid():
            basket = serializer.save()
            return Response({'status': 'Added in basket', 'id': basket.id}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# def add_in_basket(request):
#
#     if request.method == 'POST':
#         form = BasketSerializer(data=request.POST)
#
#         if form.is_valid():
#             form.save()
#             return redirect('/')
#         else:
#             return HTTP_400_BAD_REQUEST
#
#     else:
#         form = BasketSerializer()
#         context = {
#             'form': form
#         }
#         return render(request, 'create.html', context)


def delete_item(request, id):
    try:
        data = get_object_or_404(Basket, id=id)
    except Exception:
        raise ValueError('Товар в корзине не найден')

    if request.method == 'POST':
        data.delete()
        return redirect('/')
    else:
        return render(request, 'delete.html')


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


class ContactListView(ListAPIView):
    serializer_class = ContactSerializer

    def get_queryset(self):

        queryset = Contact.objects.select_related('user')
        user_id = self.request.query_params.get('user_id')

        if user_id:
            queryset = queryset.filter(user_id=user_id)

        return queryset


    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            contact = serializer.save()
            return Response({'status': 'Added in contacts', 'id': contact.id}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        

# def add_contact(request):
#
#     if request.method == 'POST':
#         form = ContactSerializer(data=request.POST)
#
#         if form.is_valid():
#             form.save()
#
#             return redirect('/')
#         else:
#             return HTTP_400_BAD_REQUEST
#
#     else:
#         form = ContactSerializer()
#         context = {
#             'form': form
#         }
#         return render(request, 'create.html', context)

def delete_contact(request, id):
    try:
        data = get_object_or_404(Contact, id=id)
    except Exception:
        raise ValueError('Контакт не найден')

    if request.method == 'POST':
        data.delete()
        return redirect('/')
    else:
        return render(request, 'delete.html')

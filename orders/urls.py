"""
URL configuration for orders project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from rest_framework.routers import DefaultRouter

from backend.views import SupplierUpdate, ProductListView, ConfirmOrderView, registration, product_view, delete_contact, \
    ContactListView, BasketListView, delete_item, OrderListView, login_view, ProductSearchViewSet

r = DefaultRouter()
r.register('product-search/<int:id>/', ProductSearchViewSet)


urlpatterns = [
    path('admin/', admin.site.urls),
    path('user/registration', registration, name='регистрация'),
    path('login/', login_view, name='авторизация'),
    path('products-list/', ProductListView.as_view(), name='список товаров'),
    path('product-search/<int:id>/', product_view),
    path('add-basket/', BasketListView.as_view()),
    path('get-basket/', BasketListView.as_view()),
    path('delete-basket/<int:id>/', delete_item),
    path('supplier-update/', SupplierUpdate.as_view(), name='обновление прайса'),
    path('add-contact/', ContactListView.as_view()),
    path('get-contact/', ContactListView.as_view()),
    path('delete-contact/<int:id>/', delete_contact),
    path('order-confirmation/', ConfirmOrderView.as_view(), name='подтверждение заказа'),
    path('orders/', OrderListView.as_view()),
] + r.urls

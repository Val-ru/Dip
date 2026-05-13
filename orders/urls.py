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
# from django.contrib import admin

from django.urls import path, include
from baton.autodiscover import admin
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from backend.views import SupplierUpdate, ProductListView, product_view, \
    OrderListView, ProductSearchViewSet, OrderViewSet, ContactViewSet, RegisterView, UserProfileView, AvatarUploadView, \
    ProductImageUploadView, ProductDetailView, SocialAuthRedirectView, SocialAuthCompleteView, RollbarTestView

r = DefaultRouter()
r.register('product-search', ProductSearchViewSet)
r.register('orders', OrderViewSet, basename='order')
r.register('contacts', ContactViewSet, basename='contact')

urlpatterns = [
    path('baton/', include('baton.urls')),
    path('admin/', admin.site.urls),

    path('', include('social_django.urls', namespace='social')),
    path('api/auth/social/login/<str:provider>/', SocialAuthRedirectView.as_view(), name='social_login'),
    path('api/auth/social/complete/<str:provider>/', SocialAuthCompleteView.as_view(), name='social_complete'),

    path('api/profile/', UserProfileView.as_view(), name='profile'),
    path('api/upload-avatar/', AvatarUploadView.as_view(), name='upload_product_image'),
    path('api/upload-product-image/', ProductImageUploadView.as_view(), name='upload_avatar'),
    path('api/products/<int:pk>/', ProductDetailView.as_view(), name='product_detail'),

    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),


    path('api/register/', RegisterView.as_view(), name='register'),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/products-list/', ProductListView.as_view(), name='список товаров'),
    path('api/supplier-update/', SupplierUpdate.as_view(), name='обновление прайса'),

    path('product-search/<int:id>/', product_view, name='product_detail'),
    path('orders/', OrderListView.as_view()),
    path('test-rollbar/', RollbarTestView.as_view(), name='test-rollbar'),
] + r.urls + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += [path('silk/', include('silk.urls', namespace='silk'))]
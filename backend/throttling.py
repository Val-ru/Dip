from rest_framework.throttling import UserRateThrottle, AnonRateThrottle, SimpleRateThrottle


class RegisterThrottle(UserRateThrottle):
    """Ограничение на регистрацию"""
    scope = 'register'

class LoginThrottle(UserRateThrottle):
    """Ограничение на вход"""
    scope = 'login'

class CheckoutThrottle(UserRateThrottle):
    """Ограничение на оформление заказа"""
    scope = 'checkout'

class SupplierUpdateThrottle(UserRateThrottle):
    """Ограничение на загрузку прайса"""
    scope = 'supplier'


class BasketThrottle(UserRateThrottle):
    """Ограничение на работу с корзиной"""
    scope = 'basket'

class ProductListViewThrottle(AnonRateThrottle):
    """Ограничение на просмотр товаров для неавторизованных"""
    scope = 'anon'

    def allow_request(self, request, view):
        # Авторизованные пользователи не ограничены этим троттлером
        if request.user and request.user.is_authenticated:
            return True
        return super().allow_request(request, view)
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model

User = get_user_model()

class ThrottlingTestCase(TestCase):
    """Тесты для ограничения частоты запросов"""

    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            type='consumer'
        )

    def test_register_throttling(self):
        """Тест: ограничение на регистрацию (10 в час)"""
        url = '/api/register/'

        # Пытаемся зарегистрироваться 11 раз
        for i in range(11):
            response = self.client.post(url, {
                'username': f'user{i}',
                'email': f'user{i}@example.com',
                'type': 'consumer',
                'password': 'pass123',
                'password2': 'pass123'
            })

            if i < 10:
                # Первые 10 попыток должны быть успешными
                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
            else:
                # 11-ая попытка должна быть отклонена
                self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
                self.assertIn('Запросов слишком много', str(response.data))

    # def test_login_throttling(self):
    #     """Тесты: ограничение на вход (20 в час)"""
    #     url = '/api/token/'
    #
    #     # 21 попытка входа с неправильным паролем
    #     for i in range(21):
    #         response = self.client.post(url, {
    #             'username': 'testuser',
    #             'password': 'wrongpassword',
    #         })
    #
    #         if i < 20:
    #             # Первые 20 попыток: ошибка аутентификация (не троттлинг)
    #             self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    #         else:
    #             # 21-ая попытка - троттлинг
    #             self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


    def test_products_throttling_for_anon(self):
        """Тест: неавторизованные ограничены в просмотре товаров"""
        url = '/api/products-list/'
        # 51 запрос от неавторизованного
        for i in range(51):
            response = self.client.post(url)

            if i < 50:
                self.assertEqual(response.status_code, status.HTTP_200_OK)
            else:
                self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_no_throttling_for_authenticated_on_products(self):
        """Тест: авторизованны не ограничены в просмотре товаров"""

        # Авторизуемся
        self.client.force_authenticate(user=self.user)
        url = '/api/products-list/'

        # Делаем 60 запросов (должны пройти все)
        for i in range(60):
            response = self.client.get(url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_basket_throttling(self):
        """Тест: ограничение операции с корзиной"""
        self.client.force_authenticate(user=self.user)

        # Сначала нужно добавить товар в БД
        from backend.models import Shop, Product, ProductInfo

        shop = Shop.objects.create(name='TestShop', user=self.user)
        product = Product.objects.create(name='TestProduct', category_id=1)
        ProductInfo.objects.create(
            product=product,
            shop=shop,
            name='TestProduct',
            price=1000,
            price_rrc=1200,
            quantity=10
        )
        url = '/api/orders/basket/add'

        # 101 запрос на добавление
        for i in range(101):
            response = self.client.post(url, {
                'product_info_id': 1,
                'shop_id': 1,
                'quantity': 1
            }, format='json')

            if i < 100:
                # Первые 100 должны пройти
                self.assertEqual(response.status_code, [status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST])
            else:
                # 101-й запрос должен быть отклонен
                self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
import time
from django.test import TestCase
from backend.models import ProductInfo


class CacheSimpleTest(TestCase):
    """Простой тест для проверки кэширования"""
    def test_cache_speed(self):
        """Проверяем, что второй запрос быстрее первого"""

        # Функция для замера времени
        def get_products_time():
            start = time.time()
            count = ProductInfo.objects.count()
            difference = time.time() - start
            print(f'Товаров: {count}, время:  {difference:.6f} сек')
            return difference

        print('\n===Проверка кеширования===')

        # Первый запрос (создает кэш)
        print('Первый запрос (создание кэша):')
        first_time = get_products_time()

        # Второй запрос (из кэша)
        print('Второй запрос(из кэша):')
        second_time = get_products_time()

        # Проверяем, что второй запрос быстрее
        print(f'\n Результат:')
        print(f'Первый запрос: {first_time:.6f} cек')
        print(f'Первый запрос: {second_time:.6f} cек')

        if second_time < first_time:
            print(f'Успешно! Кэш работает. Ускорение в {first_time/second_time:.1f}x раз')
        else:
            print('Внимание! Кэш, возможно, не настроен')

        # Сам тест (если второй запрос быстрее - тест пройден)
        self.assertLess(second_time, first_time, 'Второй запрос должен быть быстрее!')
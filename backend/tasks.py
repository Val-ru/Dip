import yaml
from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail

User = get_user_model()

@shared_task
def send_welcome_email_task(user_id):
    """Отправка приветственного письма пользователю после регистрации"""
    try:
        user = User.objects.get(id=user_id)
        send_mail(
            subject='Добро пожаловать!',
            message=f'Привет, {user.username}!\n\nСпасибо за регистрацию в нашем магазине!',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return f'Письмо отправлено {user.email}'
    except User.DoesNotExist:
        return f'Пользователь {user_id} не найден'

@shared_task
def process_supplier_yaml_task(user_id, yaml_content, shop_name):
    """Асинхронная обработка yaml файла поставщика"""
    from backend.models import Shop, Category, Product, ProductInfo, Parameter, ProductParameter

    try:
        user = User.objects.get(id=user_id)

        if user.type != 'shop':
            return {'status': 'error', 'message': 'Только для магазинов'}

        data = yaml.safe_load(yaml_content)

        # Создаем или получаем магазин
        shop, _ = Shop.objects.get_or_create(
            name=data.get('shop', shop_name),
            user_id=user_id
        )
        # Обрабатываем категории
        for category in data.get('categories', []):
            category_obj, _ = Category.objects.get_or_create(
                id=category['id'],
                defaults={'name': category['name']}
            )
            category_obj.shops.add(shop.id)

        # Удаляем старые товары
        ProductInfo.objects.filter(shop_id=shop.id).delete()

        # Добавляем новые товары
        for item in data.get('goods', []):
            product, _ = Product.objects.get_or_create(
                name=item['name'],
                category_id=item['category']
            )

            ProductInfo.objects.create(
                product_id=product.id,
                name=item['name'],
                price=item['price'],
                price_rrc=item.get('price_rrc', item['price']),
                quantity=item.get('quantity', 0),
                shop_id=shop.id
            )
        return {'status': 'ok', 'message': f'Загружено {len(data.get("goods", []))} товаров'}

    except Exception as e:
        return {'status': 'error', 'message': str(e)}


@shared_task
def cleanup_old_baskets_task():
    """Удаление пустых корзин, которым больше 7 дней"""
    from datetime import timedelta
    from django.utils import timezone
    from backend.models import Order

    cutoff_date = timezone.now() - timedelta(days=7)

    old_baskets = Order.objects.select_related('user').filter(
        status='basket',
        dt__lt=cutoff_date,
        ordered_items__isnull=True
    )
    count = old_baskets.count()
    old_baskets.delete()

    return f'Удалено {count} старых корзин'

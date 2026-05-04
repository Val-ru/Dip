
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import UserManager
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.utils.translation import gettext_lazy as _
from django_rest_passwordreset.tokens import get_token_generator


class UserManager(BaseUserManager):

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):

        if not email:
            raise ValueError('The given email must be set.')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


USER_TYPE_CHOICES = (
    ('shop', 'Магазин'),
    ('consumer', 'Покупатель')
)
STATE_CHOICES = (
('new', 'Новый'),
('confirmed', 'Подтвержден'),
('assembled', 'Собран'),
('sent', 'Отправлен'),
('delivered', 'Доставлен'),
('canceled', 'Отменен'),
('basket', 'Статус корзины')
)

class User(AbstractUser):
    type = models.CharField(
        verbose_name='Тип пользователя',
        choises=USER_TYPE_CHOICES,
        max_length=10,
        default='consumer',
    )
# class User(models.Model):
#
#     username_validator = UnicodeUsernameValidator()
#
#     username = models.CharField(
#         _('username'),
#         max_length=100,
#         help_text=_('Required. 100 characters or fewer. Letters, digits and @/./+/-/_ only.'),
#         validators=[username_validator],
#         error_messages={
#             'unique': _('A user with that username already exists.')
#         }
#     )
#     email = models.EmailField(_('email address'), unique=True)
#     first_name = models.CharField(_('first_name'), max_length=30, blank=True)
#     last_name = models.CharField(_('last_name'), max_length=30, blank=True)
#
#
#     is_active = models.BooleanField(
#         _('active'),
#         default=True,
#         help_text=_(
#             'Designates whether this user should be treated as active. '
#             'Unselect this instead of deleting accounts.'
#         )
#     )
#
#     type = models.CharField(verbose_name='Тип пользователя', choices=USER_TYPE_CHOICES, max_length=10, default='consumer')
#
#     objects = UserManager()
#     USERNAME_FIELD = 'email'
#     REQUIRED_FIELDS = []
#
#     def __str__(self):
#         return f'{self.first_name} {self.last_name}'
#
#     class Meta:
#         verbose_name = 'Пользователь'
#         verbose_name_plural = 'Список пользователей'
#         ordering = ('email',)


class Shop(models.Model):
    name = models.CharField(max_length=50)
    url = models.URLField(null=True, blank=True)
    user = models.OneToOneField(User, verbose_name='Пользователь',
                                blank=True, null=True,
                                on_delete=models.CASCADE)
    state = models.BooleanField(verbose_name='Статус получения заказов', default=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Магазин'
        verbose_name_plural = 'Список магазинов'
        ordering = ('-name',)


class Category(models.Model):
    shops = models.ManyToManyField(Shop, related_name='categories')
    name = models.CharField(max_length=50)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Список категорий'
        ordering = ('-name',)


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Продукт'
        verbose_name_plural = 'Список продуктов'
        ordering = ('-name',)


class ProductInfo(models.Model):
    DoesNotExist = None
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='prod_info')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='prod_info')

    name = models.CharField(max_length=50)
    quantity = models.IntegerField()
    price = models.IntegerField()
    price_rrc = models.IntegerField()

    class Meta:
        verbose_name = 'Информация о продукте'
        verbose_name_plural = 'Вся информация о продуктах'

class Basket(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='basket')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='basket')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='basket')
    quantity = models.IntegerField()

    class Meta:
        verbose_name = 'Корзина'
        verbose_name_plural = 'Корзина с товарами'


class Parameter(models.Model):
    name = models.CharField(max_length=50)

    class Meta:
        verbose_name = 'Имя параметра'
        verbose_name_plural = 'Список имен параметров'
        ordering = ('-name',)

    def __str__(self):
        return self.name


class ProductParameter(models.Model):
    product_info = models.ForeignKey(ProductInfo, on_delete=models.CASCADE, related_name='prod_parameters')
    parameter = models.ForeignKey(Parameter, on_delete=models.CASCADE, related_name='prod_parameters')

    value = models.CharField(max_length=50)

    class Meta:
        verbose_name = 'Параметр'
        verbose_name_plural = 'Список параметров'


class Contact(models.Model):
    type = models.CharField()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contacts')
    city = models.CharField(max_length=50)
    street = models.CharField(max_length=50)
    house = models.CharField(max_length=20)
    structure = models.CharField(max_length=20)
    building = models.CharField(max_length=20)
    apartment = models.CharField(max_length=20)
    phone = models.CharField(max_length=25)

    def __str__(self):
        return f'{self.city}{self.street}{self.house}'

    class Meta:
        verbose_name = 'Контакты пользователя'
        verbose_name_plural = 'Список контактов пользователя'

class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    dt = models.DateTimeField(auto_now_add=True)
    status = models.CharField(choices=STATE_CHOICES, max_length=20)
    contact = models.ForeignKey(Contact, on_delete=models.CASCADE)

    def __str__(self):
        return str(self.dt)

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Список заказов'
        ordering = ('-dt',)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='ordered_items')
    product_info = models.ForeignKey(ProductInfo, on_delete=models.CASCADE, related_name='ordered_items')
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='ordered_items')
    quantity = models.IntegerField()

    class Meta:
        verbose_name = 'Заказанная позиция'
        verbose_name_plural = 'Список заказанных позиций'


class ConfirmEmailToken(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name='confirm_email_tokens',
                             verbose_name=_('User witch associated to this password reset token')
                             )

    created_at = models.DateTimeField(auto_now_add=True,
                                      verbose_name=_('When was this token generated')
                                      )

    key = models.CharField(_('Key'), max_length=64,
                           db_index=True, unique=True
                           )

    @staticmethod
    def generate_key():
        return get_token_generator().generate_token()

    def save(self, *args, **kwargs):
        if not self.key:
            self.key = self.generate_key()
        return super(ConfirmEmailToken, self).save(*args, **kwargs)

    def __str__(self):
        return 'Password reset token for user {user}'.format(user=self.user)

    class Meta:
        verbose_name = 'Токен подтверждения email'
        verbose_name_plural = 'Токены для подтверждения email'
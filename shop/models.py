from django.db import models
from django.db.models import Q


class ProductQuerySet(models.QuerySet):
    """Отбор товаров по их доступности покупателю."""

    def public(self):
        """Товары, которые магазин показывает без промокода.

        Товар считается общедоступным, если он не закреплён ни за одним
        промокодом.
        """
        return self.filter(promo_codes__isnull=True)

    def available_for(self, promo):
        """Товары, доступные покупателю с указанным промокодом.

        Это общедоступные товары плюс товары, которые открывает промокод
        ``promo``. Если промокод не введён, остаются только общедоступные.
        """
        if promo is None:
            return self.public()
        return self.filter(
            Q(promo_codes__isnull=True) | Q(promo_codes=promo)).distinct()


class Product(models.Model):
    """Товар магазина."""

    name = models.CharField(max_length=200)
    price = models.PositiveIntegerField()

    objects = ProductQuerySet.as_manager()

    class Meta:
        # Порядок товаров на витрине не должен зависеть от того, как
        # PostgreSQL вернёт строки: без него список меняется от запуска
        # к запуску, и проверить витрину тестом нельзя.
        ordering = ['pk']

    def __str__(self):
        return self.name

    @property
    def is_promo_only(self):
        """Показывается ли товар только при вводе промокода."""
        return self.promo_codes.exists()


class PromoCode(models.Model):
    """Промокод, открывающий покупателю доступ к отдельным товарам.

    Индивидуальное задание варианта 6: покупатель вводит промокод, после
    чего ему показываются дополнительные товары. Промокодов несколько, и
    каждый открывает свой набор товаров.
    """

    SESSION_KEY = 'promo_code'

    code = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    products = models.ManyToManyField(Product, related_name='promo_codes',
                                      blank=True)

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        """Приводит код к единому виду, чтобы поиск не зависел от регистра."""
        self.code = self.normalize(self.code)
        return super().save(*args, **kwargs)

    @staticmethod
    def normalize(raw):
        """Убирает пробелы по краям и приводит код к верхнему регистру."""
        return (raw or '').strip().upper()

    @classmethod
    def find_active(cls, raw):
        """Действующий промокод по введённой строке либо ``None``."""
        code = cls.normalize(raw)
        if not code:
            return None
        return cls.objects.filter(code=code, is_active=True).first()

    @classmethod
    def from_session(cls, session):
        """Промокод, применённый покупателем в текущей сессии.

        Промокод перечитывается из базы при каждом обращении: если его
        отключили после того, как покупатель его ввёл, доступ к товарам
        закрывается сразу, а не до конца сессии.
        """
        return cls.find_active(session.get(cls.SESSION_KEY))

    def apply_to_session(self, session):
        """Запоминает промокод в сессии покупателя."""
        session[self.SESSION_KEY] = self.code

    @classmethod
    def clear_session(cls, session):
        """Отменяет промокод, применённый покупателем."""
        session.pop(cls.SESSION_KEY, None)


class Purchase(models.Model):
    """Покупка товара."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    person = models.CharField(max_length=200)
    address = models.CharField(max_length=200)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return '{} -- {}'.format(self.person, self.product)

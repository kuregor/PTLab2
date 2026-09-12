"""Тесты ограничений модели и правил целостности данных.

Часть требований к данным описана не кодом приложения, а самой моделью:
уникальность промокода, длина строковых полей, неотрицательная цена,
поведение при удалении связанных записей. Эти требования проверяются
отдельно от бизнес-логики.
"""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from shop.models import Product, PromoCode, Purchase


class PromoCodeConstraintsTestCase(TestCase):
    def setUp(self):
        self.promo = PromoCode.objects.create(code="GAMER")

    def test_code_is_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PromoCode.objects.create(code="GAMER")

    def test_code_written_in_another_case_is_a_duplicate(self):
        # Коды нормализуются при сохранении, поэтому "gamer" и "GAMER" --
        # один и тот же промокод, а не два разных.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PromoCode.objects.create(code="  gamer ")

    def test_is_active_defaults_to_true(self):
        self.assertTrue(PromoCode.objects.create(code="PRO").is_active)

    def test_description_may_be_empty(self):
        promo = PromoCode(code="PRO")
        promo.full_clean()
        self.assertEqual(promo.description, '')

    def test_too_long_code_is_rejected(self):
        with self.assertRaises(ValidationError):
            PromoCode(code='X' * 33).full_clean()

    def test_promo_may_have_no_products(self):
        self.assertEqual(self.promo.products.count(), 0)


class ProductConstraintsTestCase(TestCase):
    def test_negative_price_is_rejected(self):
        with self.assertRaises(ValidationError):
            Product(name="монитор", price=-1).full_clean()

    def test_zero_price_is_allowed(self):
        Product(name="подарок", price=0).full_clean()

    def test_too_long_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            Product(name='я' * 201, price=100).full_clean()

    def test_products_are_ordered_by_primary_key(self):
        # Порядок задан в Meta, иначе витрина зависела бы от того, как
        # PostgreSQL вернёт строки.
        first = Product.objects.create(name="первый", price=1)
        second = Product.objects.create(name="второй", price=2)
        self.assertEqual(list(Product.objects.all()), [first, second])


class DeletionTestCase(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name="видеокарта", price=84990)
        self.promo = PromoCode.objects.create(code="GAMER")
        self.promo.products.set([self.product])

    def test_deleting_product_deletes_its_purchases(self):
        Purchase.objects.create(product=self.product, person="Иванов",
                                address="ул. Светлая, 1")
        self.product.delete()
        self.assertEqual(Purchase.objects.count(), 0)

    def test_deleting_purchase_keeps_the_product(self):
        purchase = Purchase.objects.create(product=self.product,
                                           person="Иванов",
                                           address="ул. Светлая, 1")
        purchase.delete()
        self.assertEqual(Product.objects.count(), 1)

    def test_deleting_promo_makes_its_products_public(self):
        # Товар считается закрытым, пока за ним закреплён промокод.
        # Вместе с последним промокодом товар становится общедоступным.
        self.promo.delete()
        self.assertIn(self.product, Product.objects.public())

    def test_deleting_product_does_not_delete_the_promo(self):
        self.product.delete()
        self.assertEqual(PromoCode.objects.count(), 1)

    def test_removing_product_from_promo_makes_it_public(self):
        self.promo.products.remove(self.product)
        self.assertIn(self.product, Product.objects.public())

    def test_product_stays_closed_while_another_promo_keeps_it(self):
        second = PromoCode.objects.create(code="PRO")
        second.products.add(self.product)

        self.promo.delete()

        self.assertNotIn(self.product, Product.objects.public())
        self.assertIn(self.product, Product.objects.available_for(second))

"""Тесты начальных данных магазина.

Фикстура products.yaml -- это не просто набор строк в базе: на ней
держится описанное в README поведение магазина (какие промокоды есть и
что каждый из них открывает). Тесты фиксируют состав фикстуры, чтобы
случайная правка данных не разошлась с документацией.
"""
from django.test import TestCase

from shop.models import Product, PromoCode


class FixtureTestCase(TestCase):
    fixtures = ['products.yaml']

    EXPECTED_PROMOS = {
        'GAMER': 3,
        'PRO': 3,
        'STUDENT': 2,
        'SALE2024': 1,
    }

    def test_products_are_loaded(self):
        self.assertEqual(Product.objects.count(), 14)

    def test_promo_codes_are_loaded(self):
        self.assertEqual(PromoCode.objects.count(), 4)
        self.assertCountEqual(
            PromoCode.objects.values_list('code', flat=True),
            self.EXPECTED_PROMOS)

    def test_five_products_are_public(self):
        self.assertEqual(Product.objects.public().count(), 5)

    def test_each_promo_opens_expected_number_of_products(self):
        for code, count in self.EXPECTED_PROMOS.items():
            with self.subTest(code=code):
                promo = PromoCode.objects.get(code=code)
                self.assertEqual(promo.products.count(), count)

    def test_only_sale2024_is_inactive(self):
        self.assertQuerySetEqual(
            PromoCode.objects.filter(is_active=False),
            ['SALE2024'], transform=str)

    def test_codes_are_stored_in_upper_case(self):
        for code in PromoCode.objects.values_list('code', flat=True):
            with self.subTest(code=code):
                self.assertEqual(code, code.upper())

    def test_every_promo_has_description(self):
        self.assertFalse(PromoCode.objects.filter(description='').exists())

    def test_prices_are_positive(self):
        self.assertFalse(Product.objects.filter(price=0).exists())

    def test_product_names_are_unique(self):
        names = list(Product.objects.values_list('name', flat=True))
        self.assertEqual(len(names), len(set(names)))

    def test_active_promo_products_are_hidden_until_code_is_entered(self):
        for code in ('GAMER', 'PRO', 'STUDENT'):
            with self.subTest(code=code):
                promo = PromoCode.objects.get(code=code)
                available = Product.objects.available_for(promo)
                for product in promo.products.all():
                    self.assertNotIn(product, Product.objects.public())
                    self.assertIn(product, available)

    def test_promo_codes_do_not_share_products(self):
        # Каждый промокод варианта 6 открывает свой набор товаров.
        attached = Product.objects.filter(promo_codes__isnull=False)
        self.assertEqual(attached.count(), 9)
        self.assertEqual(attached.distinct().count(), 9)

    def test_product_of_inactive_promo_is_available_to_nobody(self):
        expired = PromoCode.objects.get(code='SALE2024')
        product = expired.products.get()

        self.assertIsNone(PromoCode.find_active('SALE2024'))
        self.assertNotIn(product, Product.objects.public())
        self.assertNotIn(product, Product.objects.available_for(None))
        for code in ('GAMER', 'PRO', 'STUDENT'):
            with self.subTest(code=code):
                promo = PromoCode.objects.get(code=code)
                self.assertNotIn(product,
                                 Product.objects.available_for(promo))

    def test_turning_the_promo_back_on_reopens_its_product(self):
        expired = PromoCode.objects.get(code='SALE2024')
        expired.is_active = True
        expired.save()

        promo = PromoCode.find_active('SALE2024')
        self.assertEqual(promo, expired)
        self.assertIn(expired.products.get(),
                      Product.objects.available_for(promo))

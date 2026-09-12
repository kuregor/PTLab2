"""Тесты формы покупки.

Форма создаётся классом PurchaseCreate автоматически из модели Purchase.
Здесь она проверяется отдельно от HTTP-слоя: так видно, какие именно
правила проверки данных даёт сама модель, а какие добавляет
представление (ограничение набора товаров проверяется в test_views).
"""
from django.forms.models import modelform_factory
from django.test import TestCase

from shop.models import Product, PromoCode, Purchase

PurchaseForm = modelform_factory(Purchase,
                                 fields=['product', 'person', 'address'])


class PurchaseFormTestCase(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name="монитор", price=14990)

    def form(self, **overrides):
        data = {'product': self.product.pk, 'person': 'Иванов',
                'address': 'ул. Светлая, 1'}
        data.update(overrides)
        return PurchaseForm(data=data)

    def test_valid_data_is_accepted(self):
        self.assertTrue(self.form().is_valid())

    def test_valid_form_creates_purchase(self):
        purchase = self.form().save()
        self.assertEqual(Purchase.objects.count(), 1)
        self.assertEqual(purchase.product, self.product)
        self.assertEqual(purchase.person, 'Иванов')
        self.assertEqual(purchase.address, 'ул. Светлая, 1')

    def test_date_is_set_automatically(self):
        # Поля date в форме нет: дату проставляет модель.
        self.assertNotIn('date', PurchaseForm.base_fields)
        self.assertIsNotNone(self.form().save().date)

    def test_every_field_is_required(self):
        for field in ('product', 'person', 'address'):
            with self.subTest(field=field):
                form = self.form(**{field: ''})
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_blank_spaces_are_not_a_valid_name(self):
        form = self.form(person='   ')
        self.assertFalse(form.is_valid())
        self.assertIn('person', form.errors)

    def test_too_long_values_are_rejected(self):
        for field in ('person', 'address'):
            with self.subTest(field=field):
                form = self.form(**{field: 'я' * 201})
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_longest_allowed_values_are_accepted(self):
        self.assertTrue(self.form(person='я' * 200,
                                  address='у' * 200).is_valid())

    def test_unknown_product_is_rejected(self):
        form = self.form(product=10000)
        self.assertFalse(form.is_valid())
        self.assertIn('product', form.errors)
        self.assertEqual(Purchase.objects.count(), 0)

    def test_product_choices_contain_all_products_by_default(self):
        # Сама форма товары не фильтрует -- это делает представление,
        # подставляя в поле список доступных покупателю товаров.
        promo = PromoCode.objects.create(code="GAMER")
        closed = Product.objects.create(name="видеокарта", price=84990)
        promo.products.set([closed])

        self.assertIn(closed, PurchaseForm().fields['product'].queryset)

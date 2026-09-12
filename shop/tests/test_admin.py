"""Тесты панели администрирования.

Через админку магазином управляет продавец: заводит товары и промокоды,
смотрит покупки. Тесты проверяют и регистрацию моделей, и то, что
страницы админки действительно открываются, и что посторонний в них не
попадёт.
"""
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from shop.admin import ProductAdmin, PromoCodeAdmin, PurchaseAdmin
from shop.models import Product, PromoCode, Purchase


class AdminRegistrationTestCase(TestCase):
    def test_all_models_are_registered(self):
        for model in (Product, PromoCode, Purchase):
            with self.subTest(model=model.__name__):
                self.assertTrue(admin.site.is_registered(model))

    def test_product_columns(self):
        self.assertEqual(ProductAdmin.list_display,
                         ('name', 'price', 'is_promo_only'))

    def test_promo_code_columns(self):
        self.assertEqual(PromoCodeAdmin.list_display,
                         ('code', 'description', 'is_active'))

    def test_promo_products_are_edited_by_a_convenient_widget(self):
        self.assertEqual(PromoCodeAdmin.filter_horizontal, ('products',))

    def test_purchase_columns(self):
        self.assertEqual(PurchaseAdmin.list_display,
                         ('product', 'person', 'address', 'date'))


class AdminPagesTestCase(TestCase):
    fixtures = ['products.yaml']

    def setUp(self):
        self.seller = get_user_model().objects.create_superuser(
            username='seller', email='seller@example.com', password='secret')

    def changelist_url(self, model):
        return reverse('admin:shop_{}_changelist'.format(
            model._meta.model_name))

    def test_anonymous_visitor_is_redirected_to_login(self):
        response = self.client.get(self.changelist_url(Product))
        self.assertEqual(response.status_code, 302)
        self.assertIn('login', response.url)

    def test_seller_sees_every_list(self):
        self.client.force_login(self.seller)
        for model in (Product, PromoCode, Purchase):
            with self.subTest(model=model.__name__):
                response = self.client.get(self.changelist_url(model))
                self.assertEqual(response.status_code, 200)

    def test_product_list_shows_products(self):
        self.client.force_login(self.seller)
        response = self.client.get(self.changelist_url(Product))
        self.assertContains(response, 'Ноутбук «Офис 14»')

    def test_promo_code_list_shows_codes(self):
        self.client.force_login(self.seller)
        response = self.client.get(self.changelist_url(PromoCode))
        for code in ('GAMER', 'PRO', 'STUDENT', 'SALE2024'):
            with self.subTest(code=code):
                self.assertContains(response, code)

    def test_promo_code_can_be_edited(self):
        self.client.force_login(self.seller)
        promo = PromoCode.objects.get(code='GAMER')
        response = self.client.get(
            reverse('admin:shop_promocode_change', args=[promo.pk]))
        self.assertEqual(response.status_code, 200)

    def test_staff_without_permissions_cannot_open_lists(self):
        clerk = get_user_model().objects.create_user(
            username='clerk', password='secret', is_staff=True)
        self.client.force_login(clerk)
        response = self.client.get(self.changelist_url(Product))
        self.assertEqual(response.status_code, 403)

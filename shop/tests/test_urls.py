"""Тесты маршрутизации: соответствие адресов и обработчиков.

Адреса страниц входят во внешний интерфейс приложения: по ним расставлены
ссылки в шаблонах, их запоминают пользователи. Тесты фиксируют и прямое
построение адреса (reverse), и обратный разбор (resolve).
"""
from django.test import SimpleTestCase
from django.urls import Resolver404, resolve, reverse

from shop import views


class ReverseTestCase(SimpleTestCase):
    def test_index_url(self):
        self.assertEqual(reverse('index'), '/')

    def test_buy_url_contains_product_id(self):
        self.assertEqual(reverse('buy', args=[5]), '/buy/5/')

    def test_buy_url_of_any_product_id(self):
        for product_id in (1, 42, 10000):
            with self.subTest(product_id=product_id):
                self.assertEqual(reverse('buy', args=[product_id]),
                                 '/buy/{}/'.format(product_id))


class ResolveTestCase(SimpleTestCase):
    def test_root_is_handled_by_index(self):
        self.assertEqual(resolve('/').func, views.index)

    def test_root_url_name(self):
        self.assertEqual(resolve('/').url_name, 'index')

    def test_buy_is_handled_by_purchase_create(self):
        match = resolve('/buy/5/')
        self.assertEqual(match.func.view_class, views.PurchaseCreate)
        self.assertEqual(match.url_name, 'buy')

    def test_product_id_is_passed_as_integer(self):
        kwargs = resolve('/buy/5/').kwargs
        self.assertEqual(kwargs, {'product_id': 5})
        self.assertIsInstance(kwargs['product_id'], int)

    def test_non_numeric_product_id_does_not_match(self):
        # Тип int в маршруте отсекает такие адреса до обращения к базе.
        with self.assertRaises(Resolver404):
            resolve('/buy/abc/')

    def test_buy_without_product_id_does_not_match(self):
        with self.assertRaises(Resolver404):
            resolve('/buy/')

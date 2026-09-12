from django.test import Client, TestCase
from django.urls import reverse

from shop.models import Product, PromoCode, Purchase


class ShopTestCase(TestCase):
    """Общая витрина для тестов представлений."""

    def setUp(self):
        self.client = Client()

        self.public = Product.objects.create(name="монитор", price=14990)
        self.gamer_only = Product.objects.create(name="видеокарта",
                                                 price=84990)
        self.pro_only = Product.objects.create(name="станция", price=249990)
        self.expired_only = Product.objects.create(name="распродажа",
                                                   price=27990)

        self.gamer = PromoCode.objects.create(code="GAMER",
                                              description="для игр")
        self.gamer.products.set([self.gamer_only])
        self.pro = PromoCode.objects.create(code="PRO")
        self.pro.products.set([self.pro_only])
        self.expired = PromoCode.objects.create(code="SALE2024",
                                                is_active=False)
        self.expired.products.set([self.expired_only])

    def apply_promo(self, code):
        """Вводит промокод так же, как это делает покупатель."""
        return self.client.get(reverse('index'), {'promo': code})


class IndexTestCase(ShopTestCase):
    def test_webpage_accessibility(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)

    def test_uses_expected_template(self):
        self.assertTemplateUsed(self.client.get(reverse('index')),
                                'shop/index.html')

    def test_shows_public_products_without_promo(self):
        response = self.client.get(reverse('index'))
        self.assertQuerySetEqual(response.context['products'], [self.public])
        self.assertContains(response, "монитор")

    def test_hides_promo_products_without_promo(self):
        response = self.client.get(reverse('index'))
        self.assertNotContains(response, "видеокарта")
        self.assertEqual(list(response.context['promo_products']), [])
        self.assertIsNone(response.context['promo'])

    def test_valid_promo_shows_additional_products(self):
        response = self.apply_promo("GAMER")
        self.assertEqual(response.context['promo'], self.gamer)
        self.assertQuerySetEqual(response.context['promo_products'],
                                 [self.gamer_only])
        self.assertContains(response, "видеокарта")

    def test_promo_is_case_insensitive(self):
        self.assertEqual(self.apply_promo("  gamer ").context['promo'],
                         self.gamer)

    def test_different_promo_codes_open_different_products(self):
        self.assertQuerySetEqual(
            self.apply_promo("PRO").context['promo_products'], [self.pro_only])

    def test_promo_does_not_open_products_of_another_promo(self):
        response = self.apply_promo("GAMER")
        self.assertNotContains(response, "станция")

    def test_unknown_promo_reports_error(self):
        response = self.apply_promo("NOSUCHCODE")
        self.assertIsNone(response.context['promo'])
        self.assertIn("NOSUCHCODE", response.context['promo_error'])

    def test_inactive_promo_reports_error(self):
        response = self.apply_promo("SALE2024")
        self.assertIsNone(response.context['promo'])
        self.assertIsNotNone(response.context['promo_error'])
        self.assertNotContains(response, "распродажа")

    def test_promo_is_remembered_between_requests(self):
        self.apply_promo("GAMER")
        response = self.client.get(reverse('index'))
        self.assertEqual(response.context['promo'], self.gamer)

    def test_empty_promo_cancels_the_previous_one(self):
        self.apply_promo("GAMER")
        response = self.apply_promo("")
        self.assertIsNone(response.context['promo'])
        self.assertIsNone(response.context['promo_error'])
        self.assertNotIn(PromoCode.SESSION_KEY, self.client.session)

    def test_new_promo_replaces_the_previous_one(self):
        self.apply_promo("GAMER")
        response = self.apply_promo("PRO")
        self.assertEqual(response.context['promo'], self.pro)
        self.assertQuerySetEqual(response.context['promo_products'],
                                 [self.pro_only])

    def test_wrong_promo_keeps_the_applied_one(self):
        self.apply_promo("GAMER")
        response = self.apply_promo("NOSUCHCODE")
        self.assertIsNotNone(response.context['promo_error'])
        self.assertEqual(self.client.session[PromoCode.SESSION_KEY], "GAMER")


class PurchaseCreateTestCase(ShopTestCase):
    def test_form_of_public_product_is_available(self):
        response = self.client.get(reverse('buy', args=[self.public.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['product'], self.public)

    def test_promo_product_is_not_available_without_promo(self):
        response = self.client.get(reverse('buy', args=[self.gamer_only.pk]))
        self.assertEqual(response.status_code, 404)

    def test_promo_product_becomes_available_with_promo(self):
        self.apply_promo("GAMER")
        response = self.client.get(reverse('buy', args=[self.gamer_only.pk]))
        self.assertEqual(response.status_code, 200)

    def test_promo_does_not_open_purchase_of_another_promo_product(self):
        self.apply_promo("GAMER")
        response = self.client.get(reverse('buy', args=[self.pro_only.pk]))
        self.assertEqual(response.status_code, 404)

    def test_purchase_of_public_product_is_created(self):
        response = self.client.post(
            reverse('buy', args=[self.public.pk]),
            {'product': self.public.pk, 'person': 'Иванов',
             'address': 'ул. Светлая, 1'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Спасибо за покупку, Иванов!")

        purchase = Purchase.objects.get()
        self.assertEqual(purchase.product, self.public)
        self.assertEqual(purchase.person, "Иванов")
        self.assertEqual(purchase.address, "ул. Светлая, 1")

    def test_purchase_of_promo_product_with_promo_is_created(self):
        self.apply_promo("GAMER")
        self.client.post(reverse('buy', args=[self.gamer_only.pk]),
                         {'product': self.gamer_only.pk, 'person': 'Петров',
                          'address': 'ул. Мира, 2'})
        self.assertEqual(Purchase.objects.get().product, self.gamer_only)

    def test_purchase_of_closed_product_by_direct_link_is_rejected(self):
        response = self.client.post(
            reverse('buy', args=[self.gamer_only.pk]),
            {'product': self.gamer_only.pk, 'person': 'Петров',
             'address': 'ул. Мира, 2'})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Purchase.objects.count(), 0)

    def test_closed_product_cannot_be_substituted_in_the_form(self):
        # Адрес открытого товара, а в теле запроса -- закрытый.
        response = self.client.post(
            reverse('buy', args=[self.public.pk]),
            {'product': self.gamer_only.pk, 'person': 'Петров',
             'address': 'ул. Мира, 2'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('product', response.context['form'].errors)
        self.assertEqual(Purchase.objects.count(), 0)

    def test_form_rejects_empty_fields(self):
        response = self.client.post(reverse('buy', args=[self.public.pk]),
                                    {'product': self.public.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Purchase.objects.count(), 0)

    def test_unknown_product_returns_404(self):
        self.assertEqual(
            self.client.get(reverse('buy', args=[10000])).status_code, 404)


class PromoSessionIsolationTestCase(ShopTestCase):
    """Промокод одного покупателя не действует на другого."""

    def setUp(self):
        super().setUp()
        self.other = Client()

    def test_promo_of_one_visitor_does_not_open_products_to_another(self):
        self.apply_promo("GAMER")

        response = self.other.get(reverse('index'))
        self.assertIsNone(response.context['promo'])
        self.assertNotContains(response, "видеокарта")

    def test_two_visitors_may_use_different_promo_codes(self):
        self.apply_promo("GAMER")
        self.other.get(reverse('index'), {'promo': 'PRO'})

        self.assertQuerySetEqual(
            self.client.get(reverse('index')).context['promo_products'],
            [self.gamer_only])
        self.assertQuerySetEqual(
            self.other.get(reverse('index')).context['promo_products'],
            [self.pro_only])

    def test_purchase_page_is_closed_to_a_visitor_without_promo(self):
        self.apply_promo("GAMER")
        url = reverse('buy', args=[self.gamer_only.pk])

        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.other.get(url).status_code, 404)


class PromoChangesTestCase(ShopTestCase):
    """Изменения промокода действуют сразу, без перезахода покупателя."""

    def test_deactivating_promo_hides_its_products(self):
        self.apply_promo("GAMER")

        self.gamer.is_active = False
        self.gamer.save()

        response = self.client.get(reverse('index'))
        self.assertIsNone(response.context['promo'])
        self.assertNotContains(response, "видеокарта")
        self.assertEqual(
            self.client.get(reverse('buy',
                                    args=[self.gamer_only.pk])).status_code,
            404)

    def test_product_removed_from_promo_becomes_public(self):
        self.gamer.products.remove(self.gamer_only)

        response = self.client.get(reverse('index'))
        self.assertIn(self.gamer_only, response.context['products'])
        self.assertEqual(
            self.client.get(reverse('buy',
                                    args=[self.gamer_only.pk])).status_code,
            200)

    def test_product_added_to_promo_disappears_from_the_showcase(self):
        self.gamer.products.add(self.public)

        response = self.client.get(reverse('index'))
        self.assertNotIn(self.public, response.context['products'])
        self.assertEqual(
            self.client.get(reverse('buy',
                                    args=[self.public.pk])).status_code, 404)


class PurchaseScenarioTestCase(ShopTestCase):
    """Сквозной сценарий покупки товара, закрытого промокодом."""

    def test_visitor_buys_a_closed_product_and_cancels_the_promo(self):
        buy_url = reverse('buy', args=[self.gamer_only.pk])

        # Без промокода товара нет ни на витрине, ни по прямой ссылке.
        showcase = self.client.get(reverse('index'))
        self.assertNotContains(showcase, "видеокарта")
        self.assertEqual(self.client.get(buy_url).status_code, 404)

        # Покупатель вводит промокод и видит дополнительный товар.
        showcase = self.apply_promo("GAMER")
        self.assertContains(showcase, "видеокарта")

        # Форма покупки открывается, покупка оформляется.
        self.assertEqual(self.client.get(buy_url).status_code, 200)
        response = self.client.post(buy_url,
                                    {'product': self.gamer_only.pk,
                                     'person': 'Иванов',
                                     'address': 'ул. Светлая, 1'})
        self.assertContains(response, "Спасибо за покупку, Иванов!")

        purchase = Purchase.objects.get()
        self.assertEqual(purchase.product, self.gamer_only)

        # После отмены промокода товар снова недоступен, а покупка
        # остаётся в базе.
        self.apply_promo("")
        self.assertEqual(self.client.get(buy_url).status_code, 404)
        self.assertEqual(Purchase.objects.count(), 1)

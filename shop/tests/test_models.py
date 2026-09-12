from datetime import datetime, timedelta

from django.test import TestCase

from shop.models import Product, PromoCode, Purchase


class ProductTestCase(TestCase):
    def setUp(self):
        Product.objects.create(name="book", price="740")
        Product.objects.create(name="pencil", price="50")

    def test_correctness_types(self):
        self.assertIsInstance(Product.objects.get(name="book").name, str)
        self.assertIsInstance(Product.objects.get(name="book").price, int)
        self.assertIsInstance(Product.objects.get(name="pencil").name, str)
        self.assertIsInstance(Product.objects.get(name="pencil").price, int)

    def test_correctness_data(self):
        self.assertTrue(Product.objects.get(name="book").price == 740)
        self.assertTrue(Product.objects.get(name="pencil").price == 50)

    def test_str(self):
        self.assertEqual(str(Product.objects.get(name="book")), "book")


class PurchaseTestCase(TestCase):
    def setUp(self):
        self.product_book = Product.objects.create(name="book", price="740")
        self.datetime = datetime.now()
        Purchase.objects.create(product=self.product_book,
                                person="Ivanov",
                                address="Svetlaya St.")

    def test_correctness_types(self):
        purchase = Purchase.objects.get(product=self.product_book)
        self.assertIsInstance(purchase.person, str)
        self.assertIsInstance(purchase.address, str)
        self.assertIsInstance(purchase.date, datetime)

    def test_correctness_data(self):
        purchase = Purchase.objects.get(product=self.product_book)
        self.assertTrue(purchase.person == "Ivanov")
        self.assertTrue(purchase.address == "Svetlaya St.")
        # Дата проставляется самой моделью, поэтому сравнение точных
        # значений зависело бы от момента пересечения границы секунды.
        self.assertLess(abs(purchase.date - self.datetime),
                        timedelta(seconds=5))

    def test_str(self):
        purchase = Purchase.objects.get(product=self.product_book)
        self.assertEqual(str(purchase), "Ivanov -- book")


class PromoCodeNormalizationTestCase(TestCase):
    def test_normalize_strips_and_upcases(self):
        self.assertEqual(PromoCode.normalize("  gamer "), "GAMER")

    def test_normalize_of_empty_values(self):
        self.assertEqual(PromoCode.normalize(""), "")
        self.assertEqual(PromoCode.normalize("   "), "")
        self.assertEqual(PromoCode.normalize(None), "")

    def test_save_normalizes_code(self):
        promo = PromoCode.objects.create(code=" gamer ")
        self.assertEqual(promo.code, "GAMER")
        self.assertEqual(PromoCode.objects.get(pk=promo.pk).code, "GAMER")

    def test_str(self):
        self.assertEqual(str(PromoCode.objects.create(code="PRO")), "PRO")


class PromoCodeLookupTestCase(TestCase):
    def setUp(self):
        self.gamer = PromoCode.objects.create(code="GAMER",
                                              description="для игр")
        self.expired = PromoCode.objects.create(code="SALE2024",
                                                is_active=False)

    def test_find_active_by_exact_code(self):
        self.assertEqual(PromoCode.find_active("GAMER"), self.gamer)

    def test_find_active_ignores_case_and_spaces(self):
        self.assertEqual(PromoCode.find_active("  gamer  "), self.gamer)

    def test_find_active_returns_none_for_unknown_code(self):
        self.assertIsNone(PromoCode.find_active("NOSUCHCODE"))

    def test_find_active_returns_none_for_inactive_code(self):
        self.assertIsNone(PromoCode.find_active("SALE2024"))

    def test_find_active_returns_none_for_empty_input(self):
        self.assertIsNone(PromoCode.find_active(""))
        self.assertIsNone(PromoCode.find_active("   "))
        self.assertIsNone(PromoCode.find_active(None))


class PromoCodeSessionTestCase(TestCase):
    def setUp(self):
        self.promo = PromoCode.objects.create(code="GAMER")
        self.session = {}

    def test_apply_and_read_back(self):
        self.promo.apply_to_session(self.session)
        self.assertEqual(self.session[PromoCode.SESSION_KEY], "GAMER")
        self.assertEqual(PromoCode.from_session(self.session), self.promo)

    def test_empty_session_has_no_promo(self):
        self.assertIsNone(PromoCode.from_session(self.session))

    def test_clear_session_cancels_promo(self):
        self.promo.apply_to_session(self.session)
        PromoCode.clear_session(self.session)
        self.assertIsNone(PromoCode.from_session(self.session))

    def test_clear_session_without_promo_does_not_fail(self):
        PromoCode.clear_session(self.session)
        self.assertIsNone(PromoCode.from_session(self.session))

    def test_deactivated_promo_stops_working_immediately(self):
        # Промокод отключили после того, как покупатель его ввёл.
        self.promo.apply_to_session(self.session)
        self.promo.is_active = False
        self.promo.save()
        self.assertIsNone(PromoCode.from_session(self.session))


class ProductAvailabilityTestCase(TestCase):
    def setUp(self):
        self.public = Product.objects.create(name="монитор", price=14990)
        self.gamer_only = Product.objects.create(name="видеокарта",
                                                 price=84990)
        self.pro_only = Product.objects.create(name="станция", price=249990)
        self.shared = Product.objects.create(name="память", price=62990)

        self.gamer = PromoCode.objects.create(code="GAMER")
        self.gamer.products.set([self.gamer_only, self.shared])
        self.pro = PromoCode.objects.create(code="PRO")
        self.pro.products.set([self.pro_only, self.shared])

    def test_public_contains_only_products_without_promo_codes(self):
        self.assertQuerySetEqual(Product.objects.public(), [self.public])

    def test_is_promo_only_flag(self):
        self.assertFalse(self.public.is_promo_only)
        self.assertTrue(self.gamer_only.is_promo_only)

    def test_available_without_promo_equals_public(self):
        self.assertQuerySetEqual(Product.objects.available_for(None),
                                 [self.public])

    def test_promo_adds_its_own_products(self):
        self.assertQuerySetEqual(
            Product.objects.available_for(self.gamer),
            [self.public, self.gamer_only, self.shared], ordered=False)

    def test_promo_does_not_open_products_of_another_promo(self):
        self.assertNotIn(self.pro_only,
                         Product.objects.available_for(self.gamer))

    def test_product_of_two_promo_codes_is_not_duplicated(self):
        available = Product.objects.available_for(self.gamer)
        self.assertEqual(list(available).count(self.shared), 1)

    def test_promo_without_products_opens_nothing_extra(self):
        empty = PromoCode.objects.create(code="EMPTY")
        self.assertQuerySetEqual(Product.objects.available_for(empty),
                                 [self.public])

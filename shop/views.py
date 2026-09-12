from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.generic.edit import CreateView

from .models import Product, PromoCode, Purchase


def index(request):
    """Витрина магазина.

    Промокод передаётся параметром ``promo``: правильный запоминается в
    сессии и открывает дополнительные товары, пустой -- отменяет ранее
    введённый, неизвестный -- выводит сообщение об ошибке.
    """
    promo = PromoCode.from_session(request.session)
    promo_error = None
    entered = request.GET.get('promo')

    if entered is not None:
        if PromoCode.normalize(entered) == '':
            PromoCode.clear_session(request.session)
            promo = None
        else:
            found = PromoCode.find_active(entered)
            if found is None:
                promo_error = ('Промокод «{}» не найден или больше '
                               'не действует'.format(entered.strip()))
            else:
                found.apply_to_session(request.session)
                promo = found

    context = {
        'products': Product.objects.public(),
        'promo': promo,
        'promo_products': (promo.products.all() if promo
                           else Product.objects.none()),
        'promo_error': promo_error,
    }
    return render(request, 'shop/index.html', context)


class PurchaseCreate(CreateView):
    """Оформление покупки выбранного товара."""

    model = Purchase
    fields = ['product', 'person', 'address']

    def available_products(self):
        """Товары, которые доступны покупателю с его промокодом."""
        promo = PromoCode.from_session(self.request.session)
        return Product.objects.available_for(promo)

    def dispatch(self, request, *args, **kwargs):
        """Закрывает доступ к товару, не открытому промокодом.

        Без этой проверки закрытый товар можно было бы купить по прямой
        ссылке вида ``/buy/<id>/``, не вводя промокод.
        """
        self.product = get_object_or_404(self.available_products(),
                                         pk=kwargs['product_id'])
        return super().dispatch(request, *args, **kwargs)

    def get_form(self, form_class=None):
        """Ограничивает выбор товара в форме доступными покупателю."""
        form = super().get_form(form_class)
        form.fields['product'].queryset = self.available_products()
        return form

    def get_initial(self):
        return {'product': self.product}

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['product'] = self.product
        return context

    def form_valid(self, form):
        self.object = form.save()
        return HttpResponse('Спасибо за покупку, {}!'.format(
            self.object.person))

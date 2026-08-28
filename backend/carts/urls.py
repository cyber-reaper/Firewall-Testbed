"""Routes owned by `carts`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    GET    /cart                                        -> Cart (totals computed)
    POST   /cart/lines        {sku,qty}                 -> 201 Cart
    PATCH  /cart/lines/{id}   {qty}                     -> 200 Cart
    DELETE /cart/lines/{id}                             -> 200 Cart
    POST   /cart/promo        {code}                    -> 200 Cart | 400
    DELETE /cart/promo                                  -> 200 Cart
"""

from django.urls import URLPattern, URLResolver, path

from carts import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("cart", views.CartView.as_view(), name="cart"),
    path("cart/lines", views.CartLinesView.as_view(), name="cart-lines"),
    path("cart/lines/<int:line_id>", views.CartLineDetailView.as_view(), name="cart-line"),
    path("cart/promo", views.CartPromoView.as_view(), name="cart-promo"),
]

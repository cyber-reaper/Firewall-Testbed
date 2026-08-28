"""Routes owned by `orders`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    POST   /checkout                 {address_id?}      -> 201 Order   (auth)
    GET    /orders                                      -> page[Order] (own only)
    GET    /orders/{number}                             -> Order       (own only, else 404)
    POST   /orders/{number}/cancel                      -> 200 Order   (own, pending|paid)
    POST   /orders/{number}/refund   {amount,reason}    -> 201 Refund  (own, <= remaining)
"""

from django.urls import URLPattern, URLResolver, path

from orders import views

# `<str:number>` rather than a slug converter: an order number is `NW-XXXXXXXX` and the customer
# types it, so the route has to accept a wrong one and let the queryset turn it into a 404.
urlpatterns: list[URLPattern | URLResolver] = [
    path("checkout", views.CheckoutView.as_view(), name="checkout"),
    path("orders", views.OrderListView.as_view(), name="order-list"),
    path("orders/<str:number>", views.OrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:number>/cancel", views.OrderCancelView.as_view(), name="order-cancel"),
    path("orders/<str:number>/refund", views.OrderRefundView.as_view(), name="order-refund"),
]

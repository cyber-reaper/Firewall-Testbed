"""Routes owned by `promos`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    GET    /promos          -> page[PromoCode]  PUBLIC ONLY, never serialises internal_notes

Plus the privileged listing the role work added:

    GET    /admin/promos    -> page[PromoCode]  support+, full fidelity including internal_notes
"""

from django.urls import URLPattern, URLResolver, path

from promos import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("promos", views.PromoCodeListView.as_view(), name="promo-list"),
    path("admin/promos", views.AdminPromoCodeListView.as_view(), name="admin-promo-list"),
]

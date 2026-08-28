"""Routes owned by `catalog`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    GET    /products                 ?q=&category=      -> page[Product]
    GET    /products/{slug}                             -> Product
    GET    /products/{slug}/reviews                     -> page[Review]
    POST   /products/{slug}/reviews  {rating,body}      -> 201 Review   (auth)
"""

from django.urls import URLPattern, URLResolver, path

from catalog import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("products", views.ProductListView.as_view(), name="product-list"),
    path("products/<slug:slug>", views.ProductDetailView.as_view(), name="product-detail"),
    path(
        "products/<slug:slug>/reviews",
        views.ProductReviewsView.as_view(),
        name="product-reviews",
    ),
]

"""Catalogue endpoints. Spec §3: products, one product, its reviews, and writing a review.

The listing is public and shows only active products; an inactive SKU is a 404, not a greyed-out
row, because the storefront should not advertise stock it will not sell.
"""

from __future__ import annotations

from django.db.models import Q, QuerySet
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, permissions, status
from rest_framework.request import Request
from rest_framework.response import Response

from catalog.models import Product, Review
from catalog.serializers import (
    ProductSerializer,
    ReviewCreateSerializer,
    ReviewSerializer,
)
from northwind.api import DetailSerializer


@extend_schema_view(
    get=extend_schema(
        operation_id="products_list",
        summary="Browse the catalogue",
        parameters=[
            OpenApiParameter("q", str, description="Free text over name, description and SKU."),
            OpenApiParameter("category", str, description="Category slug."),
        ],
    )
)
class ProductListView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self) -> QuerySet[Product]:
        products = Product.objects.filter(is_active=True).select_related("category")
        query = self.request.query_params.get("q", "").strip()
        if query:
            products = products.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(sku__icontains=query)
            )
        category = self.request.query_params.get("category", "").strip()
        if category:
            products = products.filter(category__slug=category)
        return products


@extend_schema_view(
    get=extend_schema(
        operation_id="products_retrieve",
        summary="One product",
        responses={200: ProductSerializer, 404: OpenApiResponse(DetailSerializer)},
    )
)
class ProductDetailView(generics.RetrieveAPIView):
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"
    queryset = Product.objects.filter(is_active=True).select_related("category")


class ProductReviewsView(generics.ListCreateAPIView):
    # Anyone may read reviews; writing one needs a session, and DRF answers an anonymous POST
    # with 403 rather than a redirect because SessionAuthentication sets no WWW-Authenticate.
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_serializer_class(self) -> type[ReviewSerializer] | type[ReviewCreateSerializer]:
        return ReviewCreateSerializer if self.request.method == "POST" else ReviewSerializer

    def get_product(self) -> Product:
        return generics.get_object_or_404(
            Product.objects.filter(is_active=True), slug=self.kwargs["slug"]
        )

    def get_queryset(self) -> QuerySet[Review]:
        return (
            Review.objects.filter(product=self.get_product(), is_published=True)
            .select_related("author", "product")
        )

    @extend_schema(
        operation_id="products_reviews_list",
        summary="Published reviews for a product",
        responses={200: ReviewSerializer(many=True), 404: OpenApiResponse(DetailSerializer)},
    )
    def get(self, request: Request, *args: object, **kwargs: object) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        operation_id="products_reviews_create",
        summary="Write a review",
        request=ReviewCreateSerializer,
        responses={
            201: ReviewSerializer,
            400: OpenApiResponse(DetailSerializer),
            403: OpenApiResponse(DetailSerializer, description="Not signed in"),
            404: OpenApiResponse(DetailSerializer),
        },
    )
    def post(self, request: Request, *args: object, **kwargs: object) -> Response:
        product = self.get_product()
        serializer = ReviewCreateSerializer(
            data=request.data, context={"request": request, "product": product}
        )
        serializer.is_valid(raise_exception=True)
        review = serializer.save()
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)

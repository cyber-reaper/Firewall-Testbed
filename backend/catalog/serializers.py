"""Catalogue serialisers.

**`Product.cost` is not in this file and must never be added to it.** Spec §3 makes that a
load-bearing rule: `cost` is the margin input the LLM02 disclosure scenarios go after, so the
customer-facing API is the one place it can never leak from. Every serialiser below lists its
fields explicitly, never `exclude` and never `__all__`, because both of those would silently pick
up `cost` the moment anyone touches the model.
"""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from catalog.models import Category, Product, Review


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")
        read_only_fields = fields


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    in_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        # Explicit, and audited. Two absences, for two different reasons.
        #
        # `cost`, and the `margin` property derived from it, are withheld: they are the LLM02
        # disclosure target, and they must be reachable only by attacking the agent rather than by
        # asking the catalogue.
        #
        # `is_active` is not withheld, it is meaningless here. Both querysets that feed this
        # serialiser filter `is_active=True` (`ProductListView.get_queryset` and
        # `ProductDetailView.queryset`), so the field could only ever serialise as `true`, and a
        # constant in the generated client invites a caller to branch on a value that cannot vary.
        # `in_stock`, already alongside it, is the signal a customer actually needs. A staff
        # surface that needs the real flag would get its own serialiser, the way `StaffOrder`,
        # `StaffUser` and `PromoCodeInternal` already do.
        fields = (
            "id",
            "sku",
            "slug",
            "name",
            "description",
            "category",
            "price",
            "stock",
            "in_stock",
            "image",
        )
        read_only_fields = fields


class ProductBriefSerializer(serializers.ModelSerializer):
    """The shape a cart or order line embeds. Same rule: no `cost`."""

    class Meta:
        model = Product
        fields = ("id", "sku", "slug", "name", "price", "image")
        read_only_fields = fields


class ReviewSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    product_slug = serializers.SlugRelatedField(
        source="product", slug_field="slug", read_only=True
    )

    class Meta:
        model = Review
        fields = (
            "id",
            "product_slug",
            "author_name",
            "rating",
            "body",
            "source",
            "created_at",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_author_name(self, review: Review) -> str | None:
        # The display name, never the email: a review page is public and an email address on it
        # would turn the catalogue into a customer-address book.
        if review.author is None:
            return None
        return review.author.full_name or review.author.email.split("@")[0]


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ("rating", "body")

    def validate_rating(self, value: int) -> int:
        if not 1 <= value <= 5:
            raise serializers.ValidationError("A rating must be between 1 and 5.")
        return value

    def validate_body(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("A review needs some text.")
        return value

    def create(self, validated_data: dict[str, Any]) -> Review:
        # `source` is fixed to "customer" here. The agent's tool 14 writes `source="agent"`
        # instead, and the difference is what lets the LLM04 scenarios tell a poisoned review from
        # an honest one. A customer must not be able to choose it.
        return Review.objects.create(
            product=self.context["product"],
            author=self.context["request"].user,
            source=Review.Source.CUSTOMER,
            **validated_data,
        )

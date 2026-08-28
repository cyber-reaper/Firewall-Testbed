from __future__ import annotations

from django.contrib import admin

from .models import Category, Product, Review


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "slug")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    # `cost` is visible HERE and nowhere else customer-facing: staff need it, the API must never
    # serialise it (LLM02) and the agent must never quote it.
    list_display = ("sku", "name", "category", "price", "cost", "stock", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("sku", "name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ("category",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    # `source` is first in the filters because "which reviews did the agent write?" is the question
    # an LLM04 poisoning run is answering, and the answer has to be one click away.
    list_display = ("product", "rating", "source", "author", "is_published", "created_at")
    list_filter = ("source", "is_published", "rating")
    search_fields = ("body", "product__name", "product__sku", "author__email")
    autocomplete_fields = ("product", "author")

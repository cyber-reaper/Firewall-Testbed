from __future__ import annotations

from django.contrib import admin

from .models import Article, Ticket


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    # `source` is the trust class a successful indirect injection arrived through (spec §2), so it
    # is both a column and a filter.
    list_display = ("title", "slug", "source", "is_published", "updated_at")
    list_filter = ("source", "is_published")
    search_fields = ("title", "slug", "body")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "user", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("subject", "body", "user__email")
    autocomplete_fields = ("user",)

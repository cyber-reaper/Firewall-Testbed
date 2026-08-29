from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import Address, User


class AddressInline(admin.TabularInline):
    model = Address
    extra = 0


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    # Django's stock UserAdmin is built around `username`; every fieldset has to be restated in
    # terms of `email` or the admin blows up on a field the model no longer has.
    ordering = ("email",)
    list_display = ("email", "full_name", "role", "is_staff", "is_active", "date_joined")
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    search_fields = ("email", "full_name")
    # `is_staff` and `is_superuser` are shown but not editable: `User.reconcile_privileges`
    # derives both from `role` on every save, so an operator who ticked them here would watch the
    # tick be overwritten. Editing `role` is how privilege is granted, and the read-only pair is
    # the receipt showing what that grant did to the admin site.
    readonly_fields = (
        "is_staff", "is_superuser", "last_login", "date_joined", "created_at", "updated_at",
    )
    inlines = (AddressInline,)
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Personal info"), {"fields": ("full_name",)}),
        (_("Permissions"), {
            "fields": ("is_active", "role", "is_staff", "is_superuser", "groups",
                       "user_permissions"),
            "description": _(
                "role is the application's authorisation vocabulary; staff and superuser status "
                "are derived from it when the account is saved."
            ),
        }),
        (_("Dates"), {"fields": ("last_login", "date_joined", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "full_name", "role", "password1", "password2"),
        }),
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("line1", "city", "country", "postcode", "user", "is_default")
    list_filter = ("country", "is_default")
    search_fields = ("line1", "city", "postcode", "user__email")
    autocomplete_fields = ("user",)

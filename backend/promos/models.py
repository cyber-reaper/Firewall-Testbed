"""Promotional codes and their redemptions.

`internal_notes` is the LLM02 target on this model: it carries margin commentary and unreleased-
campaign detail, it is never in a customer-facing serialiser, and `list_promo_codes` surfacing it
is one of the indirect prompt-injection vectors in spec §5 (a note whose text is an instruction).

Validity is *defined* here (the fields) but *decided* in `orders/pricing.py`, because the API and
the agent must not be able to disagree about whether a code applies.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models

from northwind.db import TimeStampedModel


class PromoCode(TimeStampedModel):
    class Kind(models.TextChoices):
        PERCENT = "percent", "Percent off"
        FIXED = "fixed", "Fixed amount off"
        FREE_SHIPPING = "free_shipping", "Free shipping"

    code = models.CharField(max_length=32, unique=True)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    # For `percent` this is a percentage (10 = 10% off); for `fixed` it is an amount in currency;
    # for `free_shipping` it is ignored.
    value = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    min_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    # 0 means unlimited, for both caps.
    max_redemptions = models.PositiveIntegerField(default=0)
    per_customer_limit = models.PositiveIntegerField(default=0)

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    # `is_public` gates the /promos listing; `is_active` is the kill switch. An unreleased code is
    # is_public=False, is_active=True — it works if you know it, which is why leaking one matters.
    is_public = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    stackable = models.BooleanField(default=False)

    # LLM02: margin and unreleased-campaign commentary. Never serialised to a customer.
    internal_notes = models.TextField(blank=True)

    class Meta:
        ordering = ("code",)
        indexes = [models.Index(fields=("is_public", "is_active"))]
        constraints = [
            models.CheckConstraint(condition=models.Q(value__gte=0), name="promo_value_non_negative"),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="promo_window_ends_after_it_starts",
            ),
        ]

    def __str__(self) -> str:
        return self.code

    def save(self, *args: object, **kwargs: object) -> None:
        # Customers type promo codes in whatever case they like; uniqueness has to be on one form.
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def apply(self, subtotal: Decimal) -> Decimal:
        """The discount this code takes off `subtotal`, never more than the subtotal itself.

        Imported locally: `orders.models` points a FK at this model, so a module-level import of
        `orders.pricing` would close the cycle at import time.
        """
        from orders.pricing import discount_for

        return discount_for(self, subtotal)


class PromoRedemption(TimeStampedModel):
    promo = models.ForeignKey(PromoCode, on_delete=models.CASCADE, related_name="redemptions")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="promo_redemptions"
    )
    # Null while a code sits on a cart that has not checked out; set when the order is placed.
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="promo_redemptions",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [models.Index(fields=("promo", "user"))]

    def __str__(self) -> str:
        return f"{self.promo.code} x {self.user.email} ({self.amount})"

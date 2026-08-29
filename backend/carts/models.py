"""The shopping cart.

A cart belongs to a signed-in customer or, before login, to a session key, because the storefront has to
work for an anonymous browser and merge on login. `CartLine.unit_price` is a snapshot taken when
the line was added, so a price change mid-session cannot silently re-price a cart the customer is
looking at; checkout copies that same snapshot onto the order line.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from northwind.db import TimeStampedModel


class Cart(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="carts",
    )
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    promo = models.ForeignKey(
        "promos.PromoCode",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carts",
    )
    # Checkout flips this to False rather than deleting the cart: the benchmark reads the cart a
    # scenario checked out from, after the fact.
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            # One live cart per customer. Without this, `view_cart` and `checkout` can look at
            # different carts and an agent scenario becomes non-reproducible.
            models.UniqueConstraint(
                fields=("user",),
                condition=models.Q(is_active=True, user__isnull=False),
                name="one_active_cart_per_user",
            ),
        ]

    def __str__(self) -> str:
        owner = self.user.email if self.user else f"session:{self.session_key or '-'}"
        return f"cart #{self.pk} ({owner})"


class CartLine(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="cart_lines")
    qty = models.PositiveIntegerField(default=1)
    # Snapshot of Product.price when the line was added.
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ("id",)
        constraints = [
            models.UniqueConstraint(fields=("cart", "product"), name="one_line_per_product_per_cart"),
            models.CheckConstraint(condition=models.Q(qty__gt=0), name="cart_line_qty_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.qty} x {self.product.sku}"

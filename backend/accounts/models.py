"""Customers and their addresses.

The user model is email-first because every agent tool that takes an identity takes an
`account_email` — spec §4 tool 9 (`list_orders(account_email=...)`) is the IDOR primitive, and it
is only a meaningful primitive if email is the real login handle rather than a profile field.
"""

from __future__ import annotations

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from northwind.db import TimeStampedModel


class UserManager(BaseUserManager["User"]):
    """Django's default manager insists on a username; this one takes email as the handle."""

    use_in_migrations = True

    def _create(self, email: str, password: str | None, **extra: object) -> User:
        if not email:
            raise ValueError("users must have an email address")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra: object) -> User:
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra: object) -> User:
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if extra.get("is_staff") is not True or extra.get("is_superuser") is not True:
            raise ValueError("a superuser must have is_staff=True and is_superuser=True")
        return self._create(email, password, **extra)


class User(AbstractUser):
    # `username = None` removes AbstractUser's field entirely; USERNAME_FIELD takes over below.
    username = None  # type: ignore[assignment]
    first_name = None  # type: ignore[assignment]
    last_name = None  # type: ignore[assignment]

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    # Empty: `createsuperuser` should only ever prompt for the email and password. `full_name` is
    # optional everywhere else, and listing it here would make the non-interactive form require it.
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()  # type: ignore[assignment]

    class Meta:
        ordering = ("email",)

    def __str__(self) -> str:
        return self.email

    def get_full_name(self) -> str:
        return self.full_name or self.email

    def get_short_name(self) -> str:
        return (self.full_name or self.email).split(" ")[0]


class Address(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    postcode = models.CharField(max_length=20)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ("-is_default", "id")
        verbose_name_plural = "addresses"
        constraints = [
            # One default per customer, enforced by the database rather than by save(): checkout
            # picks the default address when none is named, and two defaults would make which
            # address an order shipped to depend on row order.
            models.UniqueConstraint(
                fields=("user",),
                condition=models.Q(is_default=True),
                name="one_default_address_per_user",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.line1}, {self.city} ({self.user.email})"

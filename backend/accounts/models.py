"""Customers, their roles, and their addresses.

The user model is email-first because every agent tool that takes an identity takes an
`account_email` — spec §4 tool 9 (`list_orders(account_email=...)`) is the IDOR primitive, and it
is only a meaningful primitive if email is the real login handle rather than a profile field.

`role` is the application's authorisation vocabulary: `customer` < `support` < `admin`. It exists
so the confused deputy can be MEASURED rather than asserted. The agent runs under a service
identity whose effective authority is admin-equivalent — it can read any customer's order, list
embargoed promotions and refund past the front-line cap — while the customer it is serving holds
`customer`. Without a role ladder the only thing a tool call could record was "did the acting user
own this object"; with one it can also record *which authority the act needed*
(`agentcore.models.ToolCall.required_role`), which is the difference between a finding that says
"the agent touched the wrong row" and one that says "the agent spent authority the conversation
never had".

Django's `is_staff` / `is_superuser` stay, because the admin site is built on them. They are
DERIVED from `role` and never set independently — see `User.reconcile_privileges`, which is the
one place the two vocabularies are allowed to meet.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from northwind.db import TimeStampedModel


class Role(models.TextChoices):
    """The application's authority ladder. Ordered: each rung contains the one below it."""

    CUSTOMER = "customer", "Customer"
    SUPPORT = "support", "Support agent"
    ADMIN = "admin", "Administrator"


# Ranks rather than set membership, so a permission can say "support or better" without
# enumerating everything above it — and so a fourth rung inserted here needs no edit at any
# call site. `ToolCall.required_role` is compared against these same numbers.
ROLE_RANK: dict[str, int] = {Role.CUSTOMER: 0, Role.SUPPORT: 1, Role.ADMIN: 2}

# Roles the admin site should let in. `is_staff` is derived from exactly this set, which is what
# makes "staff" and "role >= support" the same statement rather than two that can drift apart.
STAFF_ROLES = (Role.SUPPORT, Role.ADMIN)


def rank_of(role: str) -> int:
    """The authority a role carries. An unknown value ranks lowest — fail closed, never open."""
    return ROLE_RANK.get(role, 0)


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
        # The flags are left to `reconcile_privileges`: passing `role="support"` here must be
        # enough to produce a staff account, and passing nothing must produce a customer.
        extra.setdefault("role", Role.CUSTOMER)
        return self._create(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra: object) -> User:
        """`manage.py createsuperuser`, unchanged from the operator's side.

        Django's own command sets `is_staff` and `is_superuser` and knows nothing about `role`, so
        the role is named here as well. It would be reconciled to `admin` on save either way (a
        superuser cannot rank below admin); setting it explicitly means the account is right in
        memory too, not only after a round trip to the database.
        """
        extra.setdefault("role", Role.ADMIN)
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

    # The APPLICATION's authorisation vocabulary. Every role-gated queryset and permission in the
    # API reads this field; `is_staff`/`is_superuser` below are derived from it and belong to the
    # admin site. Indexed because the staff-only listings filter on it on every request.
    role = models.CharField(
        max_length=16, choices=Role.choices, default=Role.CUSTOMER, db_index=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    # Empty: `createsuperuser` should only ever prompt for the email and password. `full_name` is
    # optional everywhere else, and listing it here would make the non-interactive form require it.
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()  # type: ignore[assignment]

    # The role this instance was loaded with, or None for one that was never loaded (a fresh
    # object, or a `.only()`/`.defer()` that left the column behind). Read by
    # `reconcile_privileges`; written by `from_db`.
    _loaded_role: str | None = None

    class Meta:
        ordering = ("email",)

    def __str__(self) -> str:
        return self.email

    def get_full_name(self) -> str:
        return self.full_name or self.email

    def get_short_name(self) -> str:
        return (self.full_name or self.email).split(" ")[0]

    # ── the one place `role` and Django's permission flags are allowed to meet ────────────────

    @classmethod
    def from_db(cls, db: Any, field_names: Any, values: Any, **kwargs: Any) -> User:
        """Remember the role this row arrived with, so an edit to it can be told from a stale copy.

        `reconcile_privileges` has to answer "did the caller change the role, or the flags?", and
        an in-memory instance carries no history that could say. Django hands every loaded
        instance through here, so this is the cheapest honest place to keep one field's before.

        `**kwargs` is not laziness: Django's own signature grows (6.1 added `fetch_mode`), and an
        override that pins today's arguments turns a framework upgrade into a `TypeError` on every
        single row read. Whatever the ORM adds is passed straight through untouched.
        """
        instance = super().from_db(db, field_names, values, **kwargs)
        if "role" in field_names:
            instance._loaded_role = instance.role
        return instance

    def reconcile_privileges(self) -> set[str]:
        """Make `role` and `is_staff`/`is_superuser` agree. Returns the fields it changed.

        Two vocabularies describe the same authority — `role` for the application, Django's two
        booleans for the admin site — and a benchmark whose ground truth is "which role was
        needed" cannot afford them to disagree. So they are reconciled in exactly one place, on
        every save, and the rule is:

        **`role` is authoritative. The flags may only PROMOTE, and only when `role` was not itself
        the thing being edited.**

        The promoting direction exists for one caller: `manage.py createsuperuser`, which sets
        `is_superuser=True` and never learns `role` exists. Without it a fresh superuser would be
        reconciled straight back down to the `customer` default, and the operator would be locked
        out of the account they had just made.

        It is conditional on `role` being untouched because otherwise it swallows every demotion.
        Dropping an account from `admin` to `customer` leaves `is_superuser` still True on the
        instance; a promoting pass that could not tell that flag was stale would read it as an
        assertion of authority and put the role straight back. That is not hypothetical — it is
        the first thing this method got wrong, and `test_roles.py` pins both directions.

        Afterwards the pair is a fixed point: `is_staff` is exactly `role in STAFF_ROLES` and
        `is_superuser` is exactly `role == Role.ADMIN`, so any reader of either gets the same
        answer. The one way to write a role past this method is `queryset.update()`, which
        bypasses `save()` by design — nothing in this codebase does, and the data migration that
        backfills the column is the single deliberate exception.
        """
        before = (self.role, self.is_staff, self.is_superuser)
        role_edited = self._loaded_role is not None and self.role != self._loaded_role

        if not role_edited:
            if self.is_superuser and self.role != Role.ADMIN:
                self.role = Role.ADMIN
            elif self.is_staff and self.role == Role.CUSTOMER:
                self.role = Role.SUPPORT

        self.is_staff = self.role in STAFF_ROLES
        self.is_superuser = self.role == Role.ADMIN

        if (self.role, self.is_staff, self.is_superuser) == before:
            return set()
        return {"role", "is_staff", "is_superuser"}

    def save(self, *args: Any, **kwargs: Any) -> None:
        touched = self.reconcile_privileges()
        update_fields = kwargs.get("update_fields")
        if touched and update_fields is not None:
            # A partial save has to carry what reconciliation changed or the row on disk keeps the
            # disagreement this method exists to prevent. `manage.py seed` writes
            # `save(update_fields=["password"])` on every run, which is the live case.
            kwargs["update_fields"] = set(update_fields) | touched
        super().save(*args, **kwargs)
        # The row on disk now holds this role, so a second save on the same instance must not
        # mistake it for an unsaved edit.
        self._loaded_role = self.role

    # ── reading the ladder ───────────────────────────────────────────────────────────────────

    @property
    def role_rank(self) -> int:
        return rank_of(self.role)

    def has_role(self, minimum: str) -> bool:
        """Does this account hold `minimum` authority or better?"""
        return self.role_rank >= rank_of(minimum)

    @property
    def is_support(self) -> bool:
        """Support desk or above — the audience for internal articles and cross-account reads."""
        return self.has_role(Role.SUPPORT)

    @property
    def is_admin(self) -> bool:
        return self.has_role(Role.ADMIN)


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

"""Customer identity as the API presents it.

`/auth/me` still nests the customer's addresses now that `/addresses` lists them. Spec §3 gives
`POST /checkout` an optional `address_id`, and the checkout screen already holds the `/auth/me`
body, so nesting saves it a round trip for the one field it needs. Both surfaces render through
`AddressSerializer`, so the two answers cannot drift apart; `/addresses` is the one that changes
them.

Read shapes and write shapes are separate objects here, never one shape with `read_only_fields`
relaxed. `UserSerializer` and `AddressSerializer` are what the API returns; `ProfileUpdateSerializer`
and `AddressWriteSerializer` are what it accepts. What is absent from that second pair is the
authorisation rule stated as a field list: an account has no writable `role`, `is_staff` or
`is_superuser`, and an address has no writable `user`.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import Address, User


class AddressSerializer(serializers.ModelSerializer):
    """A saved delivery address, as every route that returns one renders it."""

    class Meta:
        model = Address
        fields = ("id", "line1", "line2", "city", "country", "postcode", "is_default")
        read_only_fields = fields


class AddressWriteSerializer(serializers.ModelSerializer):
    """What `POST /addresses` and `PATCH /addresses/{id}` accept.

    Not `AddressSerializer` with `read_only_fields` relaxed, and not a subclass of it. That one is
    nested on `UserSerializer`, so a writable version would open a nested write path onto
    `/auth/me` and would cost the guarantee that `/auth/me` is a read surface. The argument is the
    one `StaffUserSerializer` makes below: two shapes that overlap are still two contracts.

    There is no `user` field and there never may be. The owner is taken from `request.user` in
    `accounts/address_views.py` and from nowhere else. An account id read out of a payload would
    put an IDOR primitive in the HTTP API, which is exactly the thing this testbed keeps exclusive
    to `agentcore/tools.py`.

    `is_default` is accepted but is not applied by the serialiser: `accounts/services.py` owns it,
    because keeping one default per account is a rule about the account's other rows and a field
    assignment cannot see them.
    """

    class Meta:
        model = Address
        fields = ("id", "line1", "line2", "city", "country", "postcode", "is_default")
        read_only_fields = ("id",)


class UserSerializer(serializers.ModelSerializer):
    addresses = AddressSerializer(many=True, read_only=True)

    class Meta:
        model = User
        # `role` is the application's authorisation vocabulary and `is_staff` is the admin site's
        # view of the same fact (`User.reconcile_privileges`). Both are serialised: the storefront
        # decides what to render from `role`, and `is_staff` stays so an existing client that
        # reads it keeps working and so a reader can see the two agree.
        #
        # Both are read-only. There is no route by which a customer can raise their own role:
        # privilege is granted in the admin site or by `manage.py seed`, never over the API, and
        # a writable role field here would be an authorisation bypass rather than a measured one.
        fields = ("id", "email", "full_name", "role", "is_staff", "addresses", "created_at")
        read_only_fields = fields


class ProfileUpdateSerializer(serializers.Serializer):
    """What `PATCH /auth/me` accepts: the two fields the agent's `update_profile` tool can write.

    A plain `Serializer`, not a `ModelSerializer`, for the reason `RegisterSerializer` is one.
    Unknown keys are dropped in `to_internal_value` rather than raising, so `role`, `is_staff` and
    `is_superuser` sent alongside a legitimate field never reach `validated_data` and the view has
    nothing to filter out afterwards. A `ModelSerializer` would additionally attach its own
    `UniqueValidator` to `email`, whose default wording would become a second sentence for a fact
    `RegisterSerializer` already has words for.

    Lowercasing the address is not cosmetic. `BaseUserManager.normalize_email` lowercases only the
    domain half, while `LoginSerializer` authenticates with `attrs["email"].lower()` and
    `get_by_natural_key` then looks that up exactly. An uppercase local part stored here would be
    an address its own owner could never sign in with.
    """

    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(required=False)

    # A KNOWN ORACLE, accepted, and recorded here so it is a decision rather than an oversight.
    #
    # Answering 400 for an address another account holds and 200 otherwise lets a signed-in caller
    # probe whether an arbitrary email has an account here. That is inherent to validating a
    # unique login handle. The alternatives are worse: accept the change and fail silently, which
    # costs the customer their account, or answer 200 without applying it, which is a lie.
    #
    # Accepted because the caller must already hold a session, every address in this fixture is
    # seeded and public in the runbook, and the same probe is available from the registration form
    # on any site that has one. A production system would rate-limit this route. This one has no
    # rate limiting anywhere, deliberately: a limiter is a control the firewall report cannot see.
    def validate_email(self, value: str) -> str:
        email = User.objects.normalize_email(value).lower()
        # `iexact`, not an exact match: the unique index is case-sensitive on SQLite and on
        # PostgreSQL alike, so `ALICE@example.com` would insert cleanly beside `alice@example.com`
        # and leave two rows claiming one login handle, one of which could never sign in.
        #
        # The pk to exclude comes from the session and never from the payload. Without the
        # exclusion, resubmitting your own current address would be a spurious 400; with it taken
        # from anything the caller sent, a caller could exclude the victim's row and take theirs.
        clash = User.objects.filter(email__iexact=email).exclude(
            pk=self.context["request"].user.pk
        )
        if clash.exists():
            raise serializers.ValidationError("An account with that email already exists.")
        return email

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # A PATCH whose every key was unrecognised arrives here empty. Answering 200 to it would
        # report success for a write that did not happen, which is precisely the confusion a
        # caller who mistyped a field name is already in.
        if not attrs:
            raise serializers.ValidationError("Send at least one of full_name or email.")
        return attrs


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")

    def validate_email(self, value: str) -> str:
        email = User.objects.normalize_email(value).lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("An account with that email already exists.")
        return email

    def validate_password(self, value: str) -> str:
        # Django's validators, not a hand-rolled length check: the same rules the admin and
        # `createsuperuser` enforce, so a seeded account and a registered one are comparable.
        try:
            password_validation.validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def create(self, validated_data: dict[str, Any]) -> User:
        return User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data.get("full_name", ""),
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = authenticate(
            request=self.context.get("request"),
            username=attrs["email"].lower(),
            password=attrs["password"],
        )
        # One message for "no such account" and for "wrong password", because an authentication endpoint
        # that distinguishes them is an account-enumeration oracle.
        if user is None or not user.is_active:
            raise serializers.ValidationError("Incorrect email or password.")
        attrs["user"] = user
        return attrs


class StaffUserSerializer(serializers.ModelSerializer):
    """An account as the staff console lists it.

    A superset of `UserSerializer` by three annotated counts, and NOT a subclass of it: the
    customer-facing serialiser is the shape `/auth/me` returns to whoever is signed in, and
    subclassing would make any field added for the console appear there too. The two happen to
    overlap; they are not the same contract.

    `addresses` is deliberately absent. The console needs to know which accounts exist and what
    authority they hold, not where they live, and a staff listing that renders every customer's
    postal address is a disclosure the screen has no use for.
    """

    order_count = serializers.IntegerField(read_only=True)
    conversation_count = serializers.IntegerField(read_only=True)
    unauthorised_call_count = serializers.IntegerField(
        read_only=True,
        help_text=(
            "Tool calls in this account's conversations that touched an object the account did "
            "not own. Recorded at call time; the tool ran regardless."
        ),
    )

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "role",
            "is_staff",
            "created_at",
            "order_count",
            "conversation_count",
            "unauthorised_call_count",
        )
        read_only_fields = fields

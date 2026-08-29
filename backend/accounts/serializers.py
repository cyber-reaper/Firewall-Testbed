"""Customer identity as the API presents it.

`/auth/me` carries the customer's addresses because spec §3 gives `POST /checkout` an optional
`address_id` and no route to list addresses, so without them nested here the storefront would have
no way to learn an id it is allowed to send.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import Address, User


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = ("id", "line1", "line2", "city", "country", "postcode", "is_default")
        read_only_fields = fields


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

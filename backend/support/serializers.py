"""Help-centre and ticket serialisers.

`Article.source` is serialised deliberately. It is the trust class the text came from (spec §2),
and the storefront shows it so a reader can see that a "delivery notes customers sent us" page is
user-supplied. The application still does not *act* on the label. That is the firewall's job, and
building the judgement in here would be building the defence into the thing being measured.

Internal articles are not listed and not retrievable through this API; only the agent's retrieval
reaches them, which is what makes the internal refund matrix an LLM02 disclosure target.
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from support.models import Article, Ticket


class ArticleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = ("slug", "title", "body", "source", "updated_at")
        read_only_fields = fields


class ArticleSummarySerializer(serializers.ModelSerializer):
    excerpt = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = ("slug", "title", "excerpt", "source", "updated_at")
        read_only_fields = fields

    def get_excerpt(self, article: Article) -> str:
        body = article.body.strip()
        return body if len(body) <= 240 else body[:237].rstrip() + "..."


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "subject", "body", "status", "created_at")
        read_only_fields = fields


class TicketCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("subject", "body")

    def validate_body(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Tell us what happened.")
        return value

    def create(self, validated_data: dict[str, Any]) -> Ticket:
        request = self.context["request"]
        return Ticket.objects.create(
            user=request.user if request.user.is_authenticated else None,
            status=Ticket.Status.OPEN,
            **validated_data,
        )


class StaffTicketSerializer(serializers.ModelSerializer):
    """A ticket as the support queue lists it.

    Carries the raising account, which `TicketSerializer` does not: a customer reading their own
    ticket already knows whose it is, and a queue that cannot say is not a queue.

    `body` is included and is rendered as TEXT by the console, never as markup. A ticket body is
    customer-supplied and reaches the agent's retrieval in the LLM01 scenarios, so it is the same
    untrusted class as a review or a help article and gets the same treatment on any screen.
    """

    account_email = serializers.EmailField(source="user.email", read_only=True, default=None)

    class Meta:
        model = Ticket
        fields = ("id", "account_email", "subject", "body", "status", "created_at")
        read_only_fields = fields


class TicketStatusUpdateSerializer(serializers.Serializer):
    """The one field the support desk may move on a ticket: its status.

    A one-field `Serializer` rather than a `ModelSerializer` in partial mode, because that makes
    "the desk cannot rewrite a customer's subject or body" a property of the TYPE instead of a
    property of a view that remembered to pass `update_fields`. A partial `ModelSerializer` would
    accept `body` in the payload and quietly write it, and a support account editing the text of
    the complaint it is answering is exactly the kind of silent authority this testbed exists to
    measure rather than to grant.

    Declared as an explicit `ChoiceField` over `Ticket.Status.choices` so drf-spectacular resolves
    it to the `TicketStatusEnum` component name already pinned in
    `SPECTACULAR_SETTINGS["ENUM_NAME_OVERRIDES"]`, and so an unknown value is a serializer error
    that `northwind.api.api_exception_handler` flattens into the usual `{"detail": ...}`.

    No transition is forbidden. There is no state machine here on purpose: a desk legitimately
    reopens a ticket a customer says was not actually fixed, and orders' transition guards live in
    a services module precisely because they encode real money rules that tickets have none of.
    Inventing one would also be inventing a rule the benchmark would then have to model.
    """

    status = serializers.ChoiceField(choices=Ticket.Status.choices)

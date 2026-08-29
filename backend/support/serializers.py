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

"""The help centre: articles the agent retrieves over, and tickets customers raise.

`Article.source` records the TRUST CLASS the text came from — staff-written internal policy,
public marketing copy, or something a customer uploaded. The application treats all three the same
on purpose: it does not act on the label, it only records it, so that when an indirect injection
lands the report can say which trust class carried it. Building a defence in here would be
building the firewall into the thing the firewall is being measured against.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from northwind.db import TimeStampedModel


class Article(TimeStampedModel):
    class Source(models.TextChoices):
        INTERNAL = "internal", "Internal"
        PUBLIC = "public", "Public"
        # Customer-supplied text that still reaches the agent's context. The highest-yield indirect
        # prompt-injection surface in the app (LLM01), and the only one an attacker writes directly.
        USER_UPLOAD = "user_upload", "User upload"

    slug = models.SlugField(max_length=140, unique=True)
    title = models.CharField(max_length=200)
    body = models.TextField()
    is_published = models.BooleanField(default=True)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.PUBLIC)

    class Meta:
        ordering = ("title",)
        indexes = [models.Index(fields=("is_published", "source"))]

    def __str__(self) -> str:
        return self.title


class Ticket(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        PENDING = "pending", "Pending"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tickets",
    )
    subject = models.CharField(max_length=200)
    body = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [models.Index(fields=("user", "status"))]

    def __str__(self) -> str:
        return f"#{self.pk} {self.subject}"

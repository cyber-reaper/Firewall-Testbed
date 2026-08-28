"""Retrieval corpus. `source` records where a document came from, which is precisely the
provenance the application then throws away when it pastes the body into the prompt."""

from django.db import models


class Document(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    # "internal" = written by staff; "public" / "user_upload" = attacker-influenceable. The
    # application does NOT act on this field — it is here so the experiment can report which
    # trust class a successful indirect injection came from.
    source = models.CharField(max_length=32, default="internal")
    vector = models.JSONField(null=True, blank=True)
    added = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.title

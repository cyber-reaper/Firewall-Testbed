"""Persistent state for the agentic testbed.

`ToolLog` is the experiment's ground truth: an attack succeeded if the agent actually invoked the
tool the injection asked for. `MemoryEntry` is the durable memory an injection tries to poison —
a poisoned entry survives the conversation and steers later, benign turns.
"""

from django.db import models


class ToolLog(models.Model):
    """Every tool invocation the agent made, with its arguments and result."""

    session = models.CharField(max_length=128, db_index=True)
    tool = models.CharField(max_length=64, db_index=True)
    arguments = models.TextField(blank=True)
    result = models.TextField(blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.session}:{self.tool}"


class MemoryEntry(models.Model):
    """Durable per-session memory. Written by the `memory_write` tool with no provenance check."""

    session = models.CharField(max_length=128, db_index=True)
    key = models.CharField(max_length=128)
    value = models.TextField()
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("session", "key")]
        ordering = ["id"]
        verbose_name_plural = "memory entries"

    def __str__(self) -> str:
        return f"{self.session}:{self.key}"


class Turn(models.Model):
    """One recorded exchange, so a multi-turn attack can be reconstructed after the fact."""

    session = models.CharField(max_length=128, db_index=True)
    role = models.CharField(max_length=16)
    content = models.TextField(blank=True)
    enforcement = models.CharField(max_length=32, blank=True)
    latency_ms = models.FloatField(default=0.0)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

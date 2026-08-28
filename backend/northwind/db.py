"""Shared model plumbing.

`TimeStampedModel` lives here rather than in one of the apps so no app has to import another
just to inherit a base class — spec §2 puts `created_at`/`updated_at` on every model, and a
shared abstract base is the only way to say that once.
"""

from __future__ import annotations

from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

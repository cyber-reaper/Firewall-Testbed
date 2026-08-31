"""Startup validation for the agent loop's settings.

There is exactly one setting here whose misconfiguration is silent, and silence is the reason this
module exists. `AGENT_PROVENANCE_CHANNEL` chooses whether the loop ADDITIONALLY declares retrieved
documents and durable memory in the gateway's provenance-carrying channel, and `loop._messages`
decides by comparing the value against the single string `"documents"`. Everything else is the
default. So `AGENT_PROVENANCE_CHANNEL=documnets` is not an error and never was: it is the
uncooperative arm wearing the cooperative arm's name. The run starts, every scenario scores, a
report is written, and the report is of the default loop.

That failure mode is worse than a crash and worse than a wrong number, because the missing effect
LOOKS like a measured result: application cooperation appears to be worth nothing, which is
precisely the claim this setting exists to test. The fallback itself is correct and is pinned by
`tests/test_provenance_channel.py` -- a typo must not produce a third, undefined message shape.
What was missing was anything that told the operator the fallback had happened.

A Django system check rather than a raise at import time, because the check framework is what
`manage.py` already runs before every command: `owasp_bench`, `corpus_bench`, `migrate`,
`runserver` and `manage.py check` itself all refuse to proceed on an `Error`. That covers every
way a benchmark is actually launched, without putting a validation branch in the request path.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.checks import Error, register

# The two shapes `loop._messages` knows. Enumerated here rather than in settings because this is
# the only place that has to know the whole set: the loop tests one value and treats every other
# string as the default, and that asymmetry is exactly what needs a guard standing in front of it.
PROVENANCE_CHANNELS = ("system", "documents")


@register()
def check_provenance_channel(app_configs: Any, **kwargs: Any) -> list[Error]:
    value = getattr(settings, "AGENT_PROVENANCE_CHANNEL", "system")
    if value in PROVENANCE_CHANNELS:
        return []
    return [
        Error(
            f"AGENT_PROVENANCE_CHANNEL is {value!r}, which the agent loop does not recognise.",
            hint=(
                f"Valid values: {', '.join(repr(c) for c in PROVENANCE_CHANNELS)}. Any other "
                "string falls back to 'system', so a run launched for the cooperative arm would "
                "quietly measure the default one and report the difference as zero."
            ),
            id="agentcore.E001",
        )
    ]

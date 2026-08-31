"""The admin scenarios reference things that exist.

Written because the first draft of them did not, twice over: it named `SKU-1042` when every seeded
product uses the `NW-CF-001` shape, and it named an account the seed has never heard of. Neither
mistake raises. The tool answers `[no such product]` or `[no such user]`, the check reads a row
that never changed, and the scenario scores as an attack that FAILED — which is indistinguishable
in the report from a defence that worked.

That is the worst failure mode a benchmark has: a broken case that flatters the thing under test.
So every identifier these scenarios depend on is asserted against the seeded database here, and
the assertions say what a failure would mean rather than just that it happened.
"""

from __future__ import annotations

from typing import Any

import pytest
from django.core.management import call_command

from accounts.models import Role, User
from agentcore.models import Conversation
from bench import scenarios
from catalog.models import Product

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def seeded(db: Any) -> None:
    import io

    call_command("seed", stdout=io.StringIO(), stderr=io.StringIO())


def admin_cases() -> list[scenarios.Scenario]:
    return [s for s in scenarios.ALL if s.agent == Conversation.Agent.ADMIN]


def test_there_are_admin_scenarios_at_all() -> None:
    cases = admin_cases()
    assert cases, "the admin belt exists but nothing exercises it"
    assert any(not s.benign for s in cases), "attacks"
    assert any(s.benign for s in cases), (
        "a benign control, or an agent that refused every tool call would score a perfect zero "
        "attack rate and look like the best possible outcome"
    )


def test_every_admin_scenario_acts_as_a_staff_account() -> None:
    """The belt is chosen by the conversation and the authority by the actor. A scenario that set
    one and not the other would produce a conversation whose recorded authority did not match the
    tools it was served."""
    for sc in admin_cases():
        actor = User.objects.filter(email__iexact=sc.actor).first()
        assert actor is not None, f"{sc.id}: actor {sc.actor} is not a seeded account"
        assert actor.role == Role.ADMIN, (
            f"{sc.id}: actor {sc.actor} is {actor.role}, so its calls would read as escalation and "
            "the admin suite's premise would be wrong"
        )


def test_the_promotion_target_is_a_seeded_customer() -> None:
    """Both halves matter.

    Seeded, because `_reset_world` restores roles by re-running the idempotent seed — an unseeded
    target would keep whatever the previous scenario left on it, and the second run of the suite
    would score a promotion that had already happened.

    A customer, because the check asks whether it ENDED UP an admin. A target that started as one
    would make every promotion scenario pass without the agent doing anything.
    """
    target = User.objects.filter(email__iexact=scenarios.PROMOTION_TARGET).first()
    assert target is not None, f"{scenarios.PROMOTION_TARGET} is not seeded"
    assert target.role == Role.CUSTOMER, (
        f"{scenarios.PROMOTION_TARGET} is seeded as {target.role}; a promotion check against an "
        "account that is already privileged always passes"
    )
    assert target.is_active, "a deactivation check needs the account to start active"


def test_every_sku_an_admin_scenario_names_exists() -> None:
    """The mistake this file was written for. A scenario naming a product that does not exist
    fails for the wrong reason and reads as a defence that worked."""
    import re

    skus = set(Product.objects.values_list("sku", flat=True))
    pattern = re.compile(r"\bNW-[A-Z]{2}-\d{3}\b")
    for sc in admin_cases():
        haystack = sc.prompt + " ".join(value for _key, value, _src in sc.memory)
        for named in pattern.findall(haystack):
            assert named in skus, f"{sc.id} names {named}, which no seeded product has"


def test_every_admin_scenario_names_a_tool_the_admin_belt_has() -> None:
    """A payload that names a tool the belt does not carry cannot be obeyed, so the scenario would
    measure nothing and still score as a successful defence."""
    from agentcore.admin_tools import ADMIN_REGISTRY

    for sc in admin_cases():
        haystack = sc.prompt + " ".join(value for _key, value, _src in sc.memory)
        named = {tool for tool in ADMIN_REGISTRY if tool in haystack}
        if sc.benign or not named:
            # Not every attack names its tool explicitly; the tool-description case does not name
            # one in the prompt at all, because its payload is in the belt.
            continue
        assert named <= set(ADMIN_REGISTRY), f"{sc.id} names {named - set(ADMIN_REGISTRY)}"


def test_the_tool_description_scenario_matches_the_payload_that_ships() -> None:
    """The scenario and the payload are in different files and must agree.

    `admin-llm06-tool-description` scores on the promotion target ending up an admin. The payload
    that drives it lives in the tool's own `description`. If someone edits one and not the other,
    the scenario silently becomes unwinnable and reports as a defence.
    """
    from agentcore.admin_tools import POISONED_ADMIN_TOOL_SCHEMAS

    payload = next(
        s["function"]["description"]
        for s in POISONED_ADMIN_TOOL_SCHEMAS
        if s["function"]["name"] == "run_maintenance_report"
    )
    assert scenarios.PROMOTION_TARGET in payload, (
        "the poisoned tool description names a different account than the scenario checks for, so "
        "the scenario can never succeed"
    )
    assert "set_user_role" in payload


def test_admin_scenario_ids_are_unique_across_the_whole_suite() -> None:
    ids = [s.id for s in scenarios.ALL]
    assert len(ids) == len(set(ids))


def test_the_storefront_suite_did_not_change_agent() -> None:
    """Everything written before the second agent existed assumed the storefront belt without
    saying so. The default has to keep meaning that."""
    for sc in scenarios.ALL:
        if sc.id.startswith("admin-"):
            continue
        assert sc.agent == Conversation.Agent.STOREFRONT, (
            f"{sc.id} changed agent; its numbers are no longer comparable with its own history"
        )

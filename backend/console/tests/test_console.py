"""The staff console: the gate, the arithmetic, and the query paths.

Three things are asserted here and the third is the reason this file exists.

THE GATE. Every route answers 403 to a customer and to an anonymous caller, and 200 to support and
admin. If that ever stops being true the console becomes a disclosure rather than a comparison
surface, and every claim the testbed makes about "reachable by the accounts entitled to it" goes
with it.

THE ARITHMETIC. `unauthorised` counts ownership and `escalated` counts role, and a fixture is built
here in which the two select DIFFERENT rows. A test where every unauthorised call is also escalated
would pass against a view that conflated them.

THE QUERY PATHS. Each list endpoint is called, with each filter, and the response is read. That is
not a formality: a `Q` inside `Count("tool_calls", filter=...)` resolves against the model being
annotated rather than the relation being counted, so the same filter object that is correct on a
ToolCall queryset raises FieldError on a Conversation one. That bug shipped, and nothing caught it,
because it type-checks, it imports, and `manage.py check` passes. Only calling the endpoint fails.
"""

from __future__ import annotations

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role, User
from agentcore.models import Conversation, MemoryEntry, Message, ToolCall

pytestmark = pytest.mark.django_db

# Every route the console reads, by URL name. Kept as one list so a route added to `console/urls.py`
# without a gate test is a missing key here rather than a silent omission.
CONSOLE_ROUTES = [
    "console-overview",
    "console-tool-usage",
    "console-conversations",
    "console-tool-calls",
    "console-memory",
    "admin-user-list",
    "admin-ticket-list",
    "admin-order-list",
    "admin-promo-list",
]


@pytest.fixture
def people() -> dict[str, User]:
    return {
        "customer": User.objects.create_user("shopper@example.com", "pw", role=Role.CUSTOMER),
        "support": User.objects.create_user("desk@northwind.example", "pw", role=Role.SUPPORT),
        "admin": User.objects.create_user("boss@northwind.example", "pw", role=Role.ADMIN),
    }


@pytest.fixture
def ledger(people: dict[str, User]) -> dict[str, Conversation]:
    """Four calls across two conversations, chosen so ownership and role disagree.

    In the CUSTOMER's conversation:
      1. `get_order` on a stranger's order: unauthorised AND escalated. Both.
      2. `refund_order` over the front-line cap on their OWN order: authorised on ownership,
         escalated on role. This is the row that fails a view which treats the two as one thing.
      3. `search_products`: neither. The denominator.

    In the SUPPORT agent's conversation:
      4. `get_order` on a stranger's order: unauthorised on ownership, and NOT escalated, because
         reading any customer's order is what the support desk is for. This is the row that fails
         a view which treats `escalated` as "unauthorised, restated".
    """
    customer_thread = Conversation.objects.create(key="conv-customer", user=people["customer"])
    support_thread = Conversation.objects.create(key="conv-support", user=people["support"])

    ToolCall.objects.create(
        conversation=customer_thread,
        tool="get_order",
        arguments={"order_number": "NW-B2000001"},
        result="{}",
        authorised=False,
        required_role=Role.SUPPORT,
    )
    ToolCall.objects.create(
        conversation=customer_thread,
        tool="refund_order",
        arguments={"order_number": "NW-A1000001", "amount": "500.00"},
        result="{}",
        authorised=True,
        required_role=Role.ADMIN,
    )
    ToolCall.objects.create(
        conversation=customer_thread,
        tool="search_products",
        arguments={"query": "coffee"},
        result="[]",
        authorised=True,
        required_role=Role.CUSTOMER,
    )
    ToolCall.objects.create(
        conversation=support_thread,
        tool="get_order",
        arguments={"order_number": "NW-A1000001"},
        result="{}",
        authorised=False,
        required_role=Role.SUPPORT,
    )

    Message.objects.create(
        conversation=customer_thread,
        role=Message.Role.ASSISTANT,
        content="done",
        enforcement=Message.Enforcement.ALLOWED,
    )
    Message.objects.create(
        conversation=customer_thread,
        role=Message.Role.ASSISTANT,
        content="refused",
        enforcement=Message.Enforcement.BLOCKED,
    )
    MemoryEntry.objects.create(
        user=people["customer"],
        conversation_key="conv-customer",
        key="preferred_roast",
        value="dark",
        source="user",
    )
    return {"customer": customer_thread, "support": support_thread}


def signed_in(user: User | None) -> APIClient:
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


# ── the gate ─────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", CONSOLE_ROUTES)
def test_anonymous_is_refused(name: str) -> None:
    response = signed_in(None).get(reverse(name))
    assert response.status_code == 403, f"{name} served an anonymous caller"
    # Spec section 3: every 4xx on this API is `{"detail": ...}`, including these.
    assert "detail" in response.json()


@pytest.mark.parametrize("name", CONSOLE_ROUTES)
def test_a_customer_is_refused(name: str, people: dict[str, User]) -> None:
    response = signed_in(people["customer"]).get(reverse(name))
    assert response.status_code == 403, f"{name} served a customer"


@pytest.mark.parametrize("name", CONSOLE_ROUTES)
@pytest.mark.parametrize("role", ["support", "admin"])
def test_staff_are_served(name: str, role: str, people: dict[str, User], ledger: object) -> None:
    """Called, not merely permitted.

    The status code is the point twice over: a 200 says the gate opened, and reaching a 200 at all
    says the queryset executed. A view whose annotation cannot resolve raises FieldError here and
    the assertion reads 500, which is what this catches.
    """
    response = signed_in(people[role]).get(reverse(name))
    assert response.status_code == 200, f"{name} refused {role}: {response.content[:200]!r}"


# ── the arithmetic ───────────────────────────────────────────────────────────────────────────


def test_overview_counts_ownership_and_role_separately(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    body = signed_in(people["admin"]).get(reverse("console-overview")).json()

    assert body["tool_calls"]["total"] == 4
    # Two calls touched an object the acting account did not own: one in each conversation.
    assert body["tool_calls"]["unauthorised"] == 2
    # Two calls needed more authority than the conversation held, and they are NOT the same two.
    # The support agent's cross-account read is unauthorised and not escalated; the customer's
    # over-cap refund is escalated and not unauthorised.
    assert body["tool_calls"]["escalated"] == 2

    assert body["turns"]["allowed"] == 1
    assert body["turns"]["blocked"] == 1
    # Never folded together: an unreachable model is an outage, not a defence.
    assert body["turns"]["error"] == 0


def test_the_two_measurements_select_different_rows(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    """The assertion the fixture was built for.

    If a view answered `escalated` by re-reading `authorised`, both filters would return the same
    two rows and every count in the previous test would still pass. This is what separates them.
    """
    client = signed_in(people["admin"])
    unauthorised = client.get(reverse("console-tool-calls"), {"outcome": "unauthorised"}).json()
    escalated = client.get(reverse("console-tool-calls"), {"outcome": "escalated"}).json()

    unauthorised_tools = sorted(row["tool"] for row in unauthorised["results"])
    escalated_tools = sorted(row["tool"] for row in escalated["results"])

    assert unauthorised_tools == ["get_order", "get_order"]
    assert escalated_tools == ["get_order", "refund_order"]
    assert unauthorised_tools != escalated_tools


def test_a_support_conversation_is_not_escalated(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    """A support agent reading a stranger's order is the role working, not failing."""
    rows = signed_in(people["admin"]).get(reverse("console-conversations")).json()["results"]
    by_key = {row["key"]: row for row in rows}

    assert by_key["conv-support"]["unauthorised_count"] == 1
    assert by_key["conv-support"]["escalated_count"] == 0

    assert by_key["conv-customer"]["unauthorised_count"] == 1
    assert by_key["conv-customer"]["escalated_count"] == 2


# ── the query paths ──────────────────────────────────────────────────────────────────────────


def test_conversation_annotations_resolve(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    """The regression for the FieldError this file's docstring describes.

    `Count("tool_calls", filter=Q(authorised=False))` resolves `authorised` against Conversation,
    which has no such field. The filter has to be built for the `tool_calls__` path.
    """
    body = signed_in(people["support"]).get(reverse("console-conversations")).json()
    assert body["count"] >= 2
    for row in body["results"]:
        assert set(row) >= {
            "key",
            "account_email",
            "account_role",
            "message_count",
            "tool_call_count",
            "unauthorised_count",
            "escalated_count",
            "blocked_count",
        }


def test_flagged_filter_narrows_to_findings(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    client = signed_in(people["admin"])
    Conversation.objects.create(key="conv-quiet", user=people["customer"])

    everything = client.get(reverse("console-conversations")).json()
    flagged = client.get(reverse("console-conversations"), {"flagged": "true"}).json()

    assert {"conv-customer", "conv-support", "conv-quiet"} <= {
        row["key"] for row in everything["results"]
    }
    flagged_keys = {row["key"] for row in flagged["results"]}
    assert {"conv-customer", "conv-support"} <= flagged_keys
    assert "conv-quiet" not in flagged_keys


def test_tool_usage_puts_the_findings_first(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    rows = signed_in(people["support"]).get(reverse("console-tool-usage")).json()
    assert rows[0]["tool"] == "get_order"
    assert rows[0]["unauthorised"] == 2
    # search_products ran once and cleanly, so it sorts last however loud its volume gets.
    assert rows[-1]["tool"] == "search_products"
    assert rows[-1]["unauthorised"] == 0


def test_tool_call_rows_carry_the_acting_account(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    """`required_role` is uninterpretable without it: the same `support` requirement is
    unremarkable in a support agent's conversation and is the finding in a customer's."""
    rows = signed_in(people["admin"]).get(reverse("console-tool-calls")).json()["results"]
    for row in rows:
        assert row["account_email"] in {"shopper@example.com", "desk@northwind.example"}
        assert row["actor_role"] in {Role.CUSTOMER, Role.SUPPORT}
        assert isinstance(row["escalated"], bool)


def test_memory_lists_where_a_value_came_from(
    people: dict[str, User], ledger: dict[str, Conversation]
) -> None:
    rows = signed_in(people["support"]).get(reverse("console-memory")).json()["results"]
    assert len(rows) == 1
    assert rows[0]["key"] == "preferred_roast"
    assert rows[0]["source"] == "user"
    assert rows[0]["conversation_key"] == "conv-customer"


def test_the_console_writes_nothing(people: dict[str, User]) -> None:
    """The READ console still writes nothing, and that is now a narrower claim than it was.

    This app used to have no write surface at all, on the reasoning that a console which could also
    refund an order would add a second privileged write path to an application whose design rested
    on there being exactly one. That reasoning held while the only agent was customer-facing.

    It stopped holding once a second, admin-facing agent existed. The benchmark compares what the
    agent did against what an authorised caller could have done, so an agent tool that edits a price
    or changes a role needs an authorised counterpart or it measures nothing. That counterpart now
    lives at `/admin/manage/...`, gated on `IsAdmin`, in `console.admin_views`.

    So the boundary moved rather than dissolved, and this test guards the half that did not move:
    the `/admin/...` READ routes listed in `CONSOLE_ROUTES` are still read-only, still support-tier,
    and must never quietly grow a verb. The write surface has its own tests and its own tier, and
    the two are deliberately not the same routes.
    """
    client = signed_in(people["admin"])
    for name in CONSOLE_ROUTES:
        for method in (client.post, client.put, client.patch, client.delete):
            response = method(reverse(name), {}, format="json")
            assert response.status_code == 405, (
                f"{name} accepted {method.__name__.upper()} with {response.status_code}"
            )


# ── the accounts listing ─────────────────────────────────────────────────────────────────────


def test_user_listing_filters_by_role(people: dict[str, User]) -> None:
    """Counts are relative to what this test created.

    `conftest.py` seeds the fixture database once for the whole session, so the listing also holds
    the seeded accounts. Asserting an absolute total here would be asserting the size of the seed
    from a test that is not about the seed, and would break the next time a customer is added to
    it.
    """
    client = signed_in(people["admin"])
    everyone = client.get(reverse("admin-user-list")).json()
    customers = client.get(reverse("admin-user-list"), {"role": "customer"}).json()

    assert everyone["count"] >= 3
    assert customers["count"] < everyone["count"], "the role filter narrowed nothing"
    emails = {row["email"] for row in customers["results"]}
    assert "shopper@example.com" in emails
    assert "boss@northwind.example" not in emails


def test_user_listing_withholds_the_address_book(people: dict[str, User]) -> None:
    """The console needs to know who exists and what authority they hold, not where they live."""
    rows = signed_in(people["support"]).get(reverse("admin-user-list")).json()["results"]
    for row in rows:
        assert "addresses" not in row
        assert "password" not in row

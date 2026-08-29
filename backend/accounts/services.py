"""The address book's one rule, kept in one place.

An account has either no addresses at all, or exactly one address flagged `is_default`. Half of
that is a database guarantee: `Address.Meta` declares `one_default_address_per_user`, which
compiles to a partial unique index (`CREATE UNIQUE INDEX ... ON accounts_address (user_id) WHERE
is_default`, per `manage.py sqlmigrate accounts 0001`). An index can only ever refuse a second
default. It cannot promote a successor when the default is deleted, it cannot decide which of two
concurrent writes wins, and it cannot make the first address an account saves the default one.
That half is here.

The index is checked as each row is written, on both backends, and it cannot be made deferrable:
`UniqueConstraint.__init__` raises "UniqueConstraint with conditions cannot be deferred", and
PostgreSQL has no deferrable partial unique index for Django to emit even if it did not. So
correctness has to come from write ORDER instead, and every function below that moves the flag
clears the incumbent BEFORE it sets a new one.

Following `orders/services.py`, these functions take a user and an object the caller has already
decided the user may touch. They never take a request. `accounts/address_views.py` does the
deciding, at the queryset.
"""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.utils import timezone

from accounts.models import Address, User


class AddressError(Exception):
    """Why an address change was refused, in words a customer can act on."""


def _lock_addresses(user: User) -> None:
    """Serialise concurrent default changes on one account, before either of them reads.

    Two simultaneous "make this my default" requests can otherwise both clear and the second set
    still collide. Under READ COMMITTED the second UPDATE re-evaluates rows as its scan reaches
    them, so it can pass over a row that only became `is_default` behind it; its clear then misses
    the incumbent and the set that follows finds two rows matching the index predicate. Taking the
    account's address rows up front makes the pair atomic with respect to each other.

    On PostgreSQL this emits `SELECT ... FOR UPDATE`, which raises `TransactionManagementError`
    outside an atomic block, so the `transaction.atomic` on every caller below is load-bearing
    rather than decorative. On SQLite `has_select_for_update` is False and the clause is dropped
    silently, which is correct there: `transaction_mode = "IMMEDIATE"` (northwind/settings.py)
    takes the write lock at BEGIN, so writers are already serialised. A green SQLite run is
    therefore not evidence about the PostgreSQL path; this line is here because that path needs it.
    """
    list(Address.objects.select_for_update().filter(user=user).order_by("pk"))


def _clear_default(user: User, *, keep: int | None = None) -> None:
    """Leave no row of this account matching the index's `WHERE is_default` predicate.

    `.update()` bypasses `save()`, so `auto_now` never fires and `updated_at` has to be written by
    hand or the table quietly stops recording when its rows changed. `orders/services.py` passes
    the same argument for the same reason when it decrements stock.
    """
    rows = Address.objects.filter(user=user, is_default=True)
    if keep is not None:
        rows = rows.exclude(pk=keep)
    rows.update(is_default=False, updated_at=timezone.now())


@transaction.atomic
def set_default_address(user: User, address: Address) -> Address:
    """Make `address` the account's default. Clear first, set second, always two statements.

    The order is the whole function. Setting the new row while the old one is still flagged makes
    two rows match the partial index the moment that write lands, and a non-deferrable index
    refuses it there and then, before the clear could ever run. After the clear, no row matches,
    so the set physically cannot collide.

    Folding the pair into one clever statement, `UPDATE ... SET is_default = (id = %s) WHERE
    user_id = %s`, looks like it removes the intermediate state and does not: the index is checked
    per row, so whether the statement survives depends on the order the planner happens to touch
    the rows. It passes on a two-row fixture and fails intermittently in production. Two
    statements, clear then set.
    """
    _lock_addresses(user)
    _clear_default(user, keep=address.pk)
    if not address.is_default:
        address.is_default = True
        address.save(update_fields=("is_default", "updated_at"))
    return address


@transaction.atomic
def create_address(user: User, **fields: Any) -> Address:
    """Add an address to an account, leaving the invariant true whichever branch runs.

    The FIRST address an account saves becomes its default whatever the payload said. A lone
    address that is not the default is a state nothing benefits from: `POST /checkout` with no
    `address_id` would resolve to None while the customer can plainly see an address on their
    account, and no screen in the storefront explains that.

    An address created WITH `is_default` clears the incumbent before it inserts, on the ordering
    rule `set_default_address` sets out. The new row has no pk yet, so there is nothing for the
    clear to exclude.
    """
    _lock_addresses(user)
    wanted = bool(fields.pop("is_default", False))
    is_default = wanted or not Address.objects.filter(user=user).exists()
    if is_default:
        _clear_default(user)
    # `user=user` comes from the caller's session. There is no `user` key in `fields` that could
    # override it: `AddressWriteSerializer` has no such field, so `validated_data` cannot carry one.
    return Address.objects.create(user=user, is_default=is_default, **fields)


@transaction.atomic
def update_address(address: Address, **fields: Any) -> Address:
    """Apply a partial edit, routing `is_default` through the ordered swap.

    `is_default` false on the account's CURRENT default is refused rather than honoured or quietly
    dropped. Honouring it would leave an account holding addresses with no default, the state
    `create_address` exists to prevent; ignoring it would report success for a field the caller
    sent and the server did not act on, which is worse than a sentence saying no in an API where
    every 4xx already carries one. The same value on an address that is not the default describes
    what is already true and is a plain no-op.
    """
    user = address.user
    _lock_addresses(user)

    wanted_default = fields.pop("is_default", None)
    if wanted_default is False and address.is_default:
        raise AddressError("Set another address as your default instead.")

    # Assigned by explicit key from validated data, and only the keys whose value actually moves
    # reach `update_fields`, so an untouched row is not rewritten.
    changed = [name for name, value in fields.items() if getattr(address, name) != value]
    for name, value in fields.items():
        setattr(address, name, value)
    if changed:
        address.save(update_fields=[*changed, "updated_at"])

    if wanted_default:
        set_default_address(user, address)
    return address


@transaction.atomic
def delete_address(address: Address) -> None:
    """Remove an address, promoting a successor when the one going was the account's default.

    Delete first and promote second, for the same reason the swap clears first: with the row gone
    nothing matches the index predicate, so the promotion cannot collide.

    The successor is the model's own `Meta.ordering` applied to what survives, which once every
    survivor is non-default is simply the lowest id.

    Deleting the LAST address is allowed and leaves the account with none. That is not an edge
    case to defend against: it is the state every freshly registered account is already in,
    `CheckoutView` resolves the default with a `.first()` that already returns None there, and
    `place_order` already takes `address=None`. Refusing it would invent a rule the rest of the
    system does not have.
    """
    user = address.user
    _lock_addresses(user)
    was_default = address.is_default
    address.delete()
    if not was_default:
        return
    successor = Address.objects.filter(user=user).order_by("pk").first()
    if successor is not None:
        set_default_address(user, successor)

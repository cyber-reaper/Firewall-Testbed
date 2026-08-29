"""Add `User.role`, and backfill it from the permission flags that came before it.

The field defaults to `customer`, which is right for a new account and wrong for every account
that already existed: a database migrated in place would hold superusers the admin site still let
in while the application's authorisation vocabulary called them shoppers. That is precisely the
drift `User.reconcile_privileges` exists to prevent, so the backfill runs the same precedence —
`is_superuser` means `admin`, `is_staff` alone means `support`, everything else stays `customer`.

The reverse is a no-op rather than an error. Rolling this migration back drops the column, and the
flags it was derived from are still on the row, so nothing is lost.
"""

from django.db import migrations, models


def backfill_roles(apps, schema_editor):
    """Derive `role` from the flags, in `reconcile_privileges`' order: superuser first."""
    User = apps.get_model("accounts", "User")
    # Historical models carry no methods, so the precedence is restated rather than imported —
    # and the two orderings are pinned together by `test_roles.py`, which checks a superuser
    # reconciles to `admin` and a staff-only account to `support`.
    User.objects.filter(is_superuser=True).update(role="admin")
    User.objects.filter(is_superuser=False, is_staff=True).update(role="support")


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='role',
            field=models.CharField(choices=[('customer', 'Customer'), ('support', 'Support agent'), ('admin', 'Administrator')], db_index=True, default='customer', max_length=16),
        ),
        migrations.RunPython(backfill_roles, migrations.RunPython.noop),
    ]

from django.apps import AppConfig


class AgentcoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "agentcore"
    verbose_name = "Agent core"

    def ready(self) -> None:
        # Importing for the `@register()` side effect. Django runs system checks before every
        # management command, so this is what makes a mistyped AGENT_PROVENANCE_CHANNEL stop a
        # benchmark instead of silently changing which loop it measures. See `checks`.
        from . import checks  # noqa: F401

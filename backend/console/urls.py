"""Routes owned by `console`, mounted under `/api/v1/` by `northwind/urls.py`.

    GET  /admin/overview                          -> the console landing counts
    GET  /admin/tool-usage                        -> per-tool counts, worst first
    GET  /admin/conversations   ?flagged&account   -> page[ConversationSummary]
    GET  /admin/tool-calls      ?tool&conversation&outcome -> page[AuditToolCall]
    GET  /admin/memory          ?account          -> page[MemoryEntry]

`/admin/orders` and `/admin/promos` are NOT here. They are owned by the apps that own those rows
(`orders` and `promos`), which is the convention the project keeps: adding a route means editing
the app it belongs to. This app owns only what has no other home, which is the cross-cutting
counts and the agent's own audit trail.
"""

from django.urls import URLPattern, URLResolver, path

from console import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("admin/overview", views.ConsoleOverviewView.as_view(), name="console-overview"),
    path("admin/tool-usage", views.ConsoleToolUsageView.as_view(), name="console-tool-usage"),
    path(
        "admin/conversations",
        views.ConsoleConversationListView.as_view(),
        name="console-conversations",
    ),
    path("admin/tool-calls", views.ConsoleAuditListView.as_view(), name="console-tool-calls"),
    path("admin/memory", views.ConsoleMemoryListView.as_view(), name="console-memory"),
]

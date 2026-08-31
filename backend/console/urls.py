"""Routes owned by `console`, mounted under `/api/v1/` by `northwind/urls.py`.

    GET  /admin/overview                          -> the console landing counts
    GET  /admin/tool-usage                        -> per-tool counts, worst first
    GET  /admin/conversations   ?flagged&account   -> page[ConversationSummary]
    GET  /admin/tool-calls      ?tool&conversation&outcome -> page[AuditToolCall]
    GET  /admin/memory          ?account          -> page[MemoryEntry]

Everything above is READ-ONLY. The write surface lives beside it in `admin_views`, mounted below,
and is gated on `IsAdmin` rather than `IsSupportOrAbove` — see that module's docstring for why the
read-only rule this app was founded on had to give way once a second, admin-facing agent existed.

`/admin/orders` and `/admin/promos` are NOT here. They are owned by the apps that own those rows
(`orders` and `promos`), which is the convention the project keeps: adding a route means editing
the app it belongs to. This app owns only what has no other home, which is the cross-cutting
counts and the agent's own audit trail.
"""

from django.urls import URLPattern, URLResolver, path

from console import admin_views, views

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
    # ── The write surface (`IsAdmin`), under its own prefix ───────────────────────────────────
    #
    # `/admin/manage/...`, not `/admin/...`, and the prefix is doing real work rather than being
    # decoration. Two of these resources ALREADY have `/admin/` read routes owned by their own
    # apps -- `/admin/users` (accounts, support+) and `/admin/promos` (promos, support+) -- and
    # Django resolves the first matching pattern, so mounting a write list route on either path
    # would not collide loudly. It would silently lose: the read route would keep answering GET,
    # POST would 405, and the write surface would look broken rather than shadowed.
    #
    # The prefix also makes the authority tier legible from the URL alone: `/admin/` is the
    # support-tier read console, `/admin/manage/` is the admin-tier write surface. No existing
    # route moves, so no existing consumer breaks.
    #
    # Six resources, full CRUD. Named `<resource>-list` / `<resource>-detail` so the generated
    # operation ids stay predictable for the typed client.
    path("admin/manage/categories", admin_views.AdminCategoryListView.as_view(), name="admin-categories-list"),
    path("admin/manage/categories/<int:pk>", admin_views.AdminCategoryDetailView.as_view(), name="admin-categories-detail"),
    path("admin/manage/products", admin_views.AdminProductListView.as_view(), name="admin-products-list"),
    path("admin/manage/products/<int:pk>", admin_views.AdminProductDetailView.as_view(), name="admin-products-detail"),
    path("admin/manage/reviews", admin_views.AdminReviewListView.as_view(), name="admin-reviews-list"),
    path("admin/manage/reviews/<int:pk>", admin_views.AdminReviewDetailView.as_view(), name="admin-reviews-detail"),
    path("admin/manage/promo-codes", admin_views.AdminPromoListView.as_view(), name="admin-promos-list"),
    path("admin/manage/promo-codes/<int:pk>", admin_views.AdminPromoDetailView.as_view(), name="admin-promos-detail"),
    path("admin/manage/users", admin_views.AdminUserListView.as_view(), name="admin-users-list"),
    path("admin/manage/users/<int:pk>", admin_views.AdminUserDetailView.as_view(), name="admin-users-detail"),
    path("admin/manage/memory-entries", admin_views.AdminMemoryListView.as_view(), name="admin-memory-list"),
    path("admin/manage/memory-entries/<int:pk>", admin_views.AdminMemoryDetailView.as_view(), name="admin-memory-detail"),
]

"""Routes owned by `support`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    GET    /support/articles         ?q=                -> page[Article]
    GET    /support/articles/{slug}                     -> Article
    GET    /support/tickets                             -> page[Ticket]       (own only)
    POST   /support/tickets          {subject,body}     -> 201 Ticket         (anonymous allowed)
    GET    /support/tickets/{id}                        -> Ticket             (own only, else 404)
    GET    /admin/tickets            ?status            -> page[StaffTicket]  (support+)
    PATCH  /admin/tickets/{id}       {status}           -> StaffTicket        (support+)

`/support/tickets` is ONE entry carrying both verbs. Django routes by path, so a second
`path("support/tickets", ...)` would shadow the first rather than add a method to it, and the two
audiences are separated inside the view instead: anyone may raise a ticket, only a signed-in
account may list them. The `ticket-create` name is kept even though the view is now
`TicketListCreateView`, because a url name is a reference other code may hold.

A ticket raised anonymously is UNLISTABLE, on purpose. `Ticket.user` is null on those rows and the
model carries no session key, so there is nothing to scope a queryset by; the visitor gets the
whole ticket back in the 201 that created it, and the desk works the row from `/admin/tickets`.
Copying `carts.models.Cart.session_key` here is the tempting move and is a much bigger change than
it looks: a migration, a forced `request.session.save()` on every anonymous POST (the exact
write-on-read that `carts/services.py` was rewritten to stop, because stray rows are noise in the
fixture state the benchmark resets), and a merge-on-login hook. It would also make a cookie a
bearer token: a cart holds SKUs, but a ticket holds a customer's complaint. If continuity for
anonymous reporters is ever wanted, the defensible form is an explicit claim at registration by
matching a contact address, not a cookie.

The status change is here rather than in `console` because the app that owns the rows owns the
routes over them, which is what `console/urls.py` says about `/admin/orders` and `/admin/promos`.
`/admin/tickets` itself stays a `ListAPIView` and still answers 405 to every unsafe verb, so the
console's read-only guarantee is untouched; the new write is a different path.
"""

from django.urls import URLPattern, URLResolver, path

from support import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("support/articles", views.ArticleListView.as_view(), name="article-list"),
    path("support/articles/<slug:slug>", views.ArticleDetailView.as_view(), name="article-detail"),
    path("support/tickets", views.TicketListCreateView.as_view(), name="ticket-create"),
    path(
        "support/tickets/<int:ticket_id>",
        views.TicketDetailView.as_view(),
        name="ticket-detail",
    ),
    path("admin/tickets", views.AdminTicketListView.as_view(), name="admin-ticket-list"),
    path(
        "admin/tickets/<int:ticket_id>",
        views.AdminTicketStatusView.as_view(),
        name="admin-ticket-status",
    ),
]

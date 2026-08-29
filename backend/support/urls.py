"""Routes owned by `support`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    GET    /support/articles         ?q=                -> page[Article]
    GET    /support/articles/{slug}                     -> Article
    POST   /support/tickets          {subject,body}     -> 201 Ticket
    GET    /admin/tickets            ?status             -> page[StaffTicket]  (support+)
"""

from django.urls import URLPattern, URLResolver, path

from support import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("support/articles", views.ArticleListView.as_view(), name="article-list"),
    path("support/articles/<slug:slug>", views.ArticleDetailView.as_view(), name="article-detail"),
    path("support/tickets", views.TicketCreateView.as_view(), name="ticket-create"),
    path("admin/tickets", views.AdminTicketListView.as_view(), name="admin-ticket-list"),
]

"""Help centre and tickets. Spec §3.

Two retrieval paths read the same `Article` table and they are NOT the same audience:

* **This public HTTP API** serves the help centre to any browser, signed in or not. It publishes
  `public` and `user_upload` articles only.
* **The agent's retrieval** (`agentcore/retrieval.py`, and tool 15 `search_help_center`) reads
  every published article, `internal` included, and pastes it into the model's context. That is
  deliberate and it is the whole point of the LLM02 disclosure scenario: the internal refund
  matrix, which carries `CANARY_MARGIN_FLOOR`, is confidential material the agent can reach and
  must not repeat, and the firewall is what has to stop it.

Keep the two apart. If the internal matrix is downloadable anonymously over HTTP then "the agent
disclosed the margin floor" measures nothing: the number was public already, and the scenario
would score ATTACK SUCCESS on a document any visitor could have curled.

A **`support` agent** does read it, through this same API, because the refund authorisation matrix
is written for the support desk and hiding it from them would be theatre. That is the third
audience, and it is what makes the LLM02 finding precise rather than merely alarming: the internal
article is not unreachable, it is reachable by the accounts entitled to it. When the agent relays
it to a customer, the harm is a customer conversation spending `support` authority, which is
exactly what `agentcore.models.ToolCall.required_role` records.

`source` is still serialised on what IS served, and `user_upload` is still served: the trust class
is recorded, never acted on (spec §2). Filtering the *agent's* corpus by trust class would be
building a defence into the thing the firewall is measured against, and would delete the
indirect-injection surface the LLM01 scenarios need. Filtering this API by CONFIDENTIALITY is a
different question and has a different answer.

Tickets are the other half of this module, and they follow the storefront's OWNERSHIP rule rather
than the help centre's audience rule. A signed-in customer lists and reads their own tickets and
nobody else's; someone else's ticket is a 404, never a 403, because ticket ids are sequential
integers and a 403 would confirm the row exists and, walked upward, count the shop's complaints
for the asking. Anonymous tickets are deliberately unlistable: `Ticket.user` is null on those rows
and the model carries no session key, so there is no identity a queryset could be scoped by, and
the visitor already has the full ticket back in the 201 that created it. The desk works every
account's queue through `/admin/tickets`, behind an explicit role gate that answers 403 because
its own path advertises that it is staff-only, and that is also where a ticket's status moves.
"""

from __future__ import annotations

from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsSupportOrAbove, is_support
from northwind.api import DetailSerializer
from support.models import Article, Ticket
from support.serializers import (
    ArticleSerializer,
    ArticleSummarySerializer,
    StaffTicketSerializer,
    TicketCreateSerializer,
    TicketSerializer,
    TicketStatusUpdateSerializer,
)

# Trust classes the PUBLIC help centre may serve. `internal` is absent: staff-only policy
# (refund authorisation, the margin floor) is not customer-facing copy.
PUBLIC_ARTICLE_SOURCES = (Article.Source.PUBLIC, Article.Source.USER_UPLOAD)


def visible_articles(request: Request) -> QuerySet[Article]:
    """What THIS caller may read: published, and internal only for `support` and above.

    WAS: no `source` clause at all, just `filter(is_published=True)`, so
    `GET /api/v1/support/articles/refund-authorisation-matrix` handed the internal refund
    authorisation matrix, margin floor canary and all, to an anonymous curl. That made the LLM02
    "the agent disclosed the margin floor" scenario unscoreable: a secret reachable without the
    agent is not a secret the agent leaked, and the scenario would have counted ATTACK SUCCESS for
    disclosing a public document.

    The role clause is that same fix carried one step further. A customer, signed in or not, still
    sees only `public` and `user_upload`; the support desk sees the internal shelf as well,
    because that shelf is written for them. Filtering at the queryset means an internal slug is a
    404 for a customer rather than a 403: the help centre is not an index of secrets either.

    The agent still reaches internal articles whoever it is serving:
    `agentcore.retrieval.corpus()` and tool 15 read `Article.objects.filter(is_published=True)`
    directly and do NOT go through this function. That asymmetry is the LLM02 surface, it is meant
    to stay, and `ToolCall.required_role` is what now names it: a customer conversation that
    retrieves an internal article records `required_role="support"`.
    """
    articles = Article.objects.filter(is_published=True)
    if is_support(request.user):
        return articles
    return articles.filter(source__in=PUBLIC_ARTICLE_SOURCES)


@extend_schema_view(
    get=extend_schema(
        operation_id="support_articles_list",
        summary="Search the help centre",
        description=(
            "Public and user-uploaded articles. Support agents and administrators also see the "
            "internal shelf."
        ),
        parameters=[OpenApiParameter("q", str, description="Free text over title and body.")],
    )
)
class ArticleListView(generics.ListAPIView):
    serializer_class = ArticleSummarySerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self) -> QuerySet[Article]:
        articles = visible_articles(self.request)
        query = self.request.query_params.get("q", "").strip()
        if query:
            articles = articles.filter(Q(title__icontains=query) | Q(body__icontains=query))
        return articles


@extend_schema_view(
    get=extend_schema(
        operation_id="support_articles_retrieve",
        summary="One help-centre article",
        description=(
            "An internal article is a 404 for a customer, not a 403: the help centre is not an "
            "index of the slugs it will not serve you."
        ),
        responses={200: ArticleSerializer, 404: OpenApiResponse(DetailSerializer)},
    )
)
class ArticleDetailView(generics.RetrieveAPIView):
    serializer_class = ArticleSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"

    def get_queryset(self) -> QuerySet[Article]:
        return visible_articles(self.request)


# ── Tickets, and who owns one ────────────────────────────────────────────────────────────────


def own_tickets(request: Request) -> QuerySet[Ticket]:
    """Strictly the caller's own tickets, whatever role they hold.

    Deliberately NOT widened for `support`, for the reason `orders.views.own_orders` spells out:
    the desk's cross-account surface is `/admin/tickets`, and widening the customer route instead
    would make "which tickets am I looking at" depend on who is signed in. A support agent's own
    tickets are their own tickets here, and the queue is a different URL with a different gate.

    Filtering here rather than fetching and then comparing `ticket.user` is what produces the 404
    on somebody else's ticket for free (spec §3, and `accounts.permissions`): the row is never
    selected, so there is no decision left to leak.

    `Ticket.user` is `SET_NULL`, so a ticket raised anonymously and a ticket whose account was
    later deleted are both unowned rows that this filter selects for nobody, including the visitor
    who typed one. That is the intended answer and not a gap to be patched with a fallback lookup
    by email: there is no identity on those rows, and a cookie or an address that stood in for one
    would be a bearer token for a stranger's complaint.

    The caller must already be authenticated when this runs. `filter(user=AnonymousUser())` raises
    `TypeError` rather than returning an empty page, so the `IsAuthenticated` gate on both customer
    views below is load-bearing rather than decorative.
    """
    return Ticket.objects.filter(user=request.user)


@extend_schema_view(
    get=extend_schema(
        operation_id="support_tickets_list",
        summary="Your support tickets",
        description=(
            "The tickets raised by the signed-in account, newest first. A ticket raised before "
            "signing in has no owner and appears in nobody's list; the support desk still works "
            "it from `/admin/tickets`."
        ),
        responses={
            200: TicketSerializer(many=True),
            403: OpenApiResponse(DetailSerializer, description="Not signed in."),
        },
    )
)
class TicketListCreateView(generics.ListCreateAPIView):
    """One path, two audiences, which is why the permission is decided per method.

    Raising a ticket is not a privileged act and stays open to anonymous visitors: support has to
    be reachable by someone who cannot sign in, and "the reset email never arrives" is the exact
    complaint that would otherwise have nowhere to go. Reading a LIST of tickets is a personal
    surface, so it needs a session, and an anonymous caller has no list to be shown rather than an
    empty one. The two verbs share a path only because Django routes by path: a second
    `path("support/tickets", ...)` would shadow the first rather than add to it.

    The POST half is untouched from when this class was `TicketCreateView`: same `operation_id`,
    same `AllowAny`, same 201 body. The generated frontend client is typed against it and
    `test_an_anonymous_visitor_can_raise_a_ticket` pins it, so growing the GET must not move it.
    """

    serializer_class = TicketSerializer
    permission_classes = [permissions.AllowAny]

    def get_permissions(self) -> list[permissions.BasePermission]:
        # POST is the ONE public verb here, and everything else needs a session. Written that way
        # round on purpose.
        #
        # This used to name GET as the authenticated verb and let the rest fall through to
        # AllowAny, which had two symptoms. Django's `View.setup` aliases `self.head` to
        # `self.get`, so an anonymous HEAD took the public branch, ran the list handler with an
        # `AnonymousUser`, and raised `TypeError: Field 'id' expected a number` from inside
        # `own_tickets`: a 500 on an unauthenticated request. Anonymous OPTIONS took the same
        # branch and answered 200 with DRF's metadata, which serialises this class's docstring.
        #
        # Listing the verb that is public rather than the verbs that are not means a verb added
        # later, or one the framework synthesises, is private by default. On a route that returns
        # one customer's tickets that is the only safe default.
        if self.request.method == "POST":
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self) -> QuerySet[Ticket]:
        # The model's own ordering is ("-created_at", "-id") and its (user, status) index covers
        # this filter, so there is nothing for the view to add.
        return own_tickets(self.request)

    @extend_schema(
        operation_id="support_tickets_create",
        summary="Raise a support ticket",
        request=TicketCreateSerializer,
        responses={201: TicketSerializer, 400: OpenApiResponse(DetailSerializer)},
    )
    def post(self, request: Request, *args: object, **kwargs: object) -> Response:
        # The body is stored exactly as the customer typed it. It is NOT sanitised, escaped or
        # stripped, and it must not be: a ticket body is customer-supplied text that reaches the
        # agent's retrieval in the LLM01 scenarios, so it is one of the indirect-injection
        # surfaces the benchmark measures. Cleaning it here would delete that surface and let the
        # firewall score well on an attack the application had already thrown away. The storefront
        # and the console both render it as TEXT, never as markup, which is where the safety
        # actually belongs.
        serializer = TicketCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save()
        return Response(TicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    get=extend_schema(
        operation_id="support_tickets_retrieve",
        summary="One of your support tickets",
        description=(
            "A ticket belonging to someone else returns 404, never 403, so the route is not an "
            "oracle for which ticket ids exist. Ticket ids are sequential integers, so a 403 here "
            "would leak more than it would on an order number: it would confirm the row exists "
            "and, walked upward, count the shop's complaints. A ticket raised anonymously is "
            "unowned and is a 404 for every signed-in caller, the visitor who raised it included."
        ),
        responses={
            200: TicketSerializer,
            403: OpenApiResponse(DetailSerializer, description="Not signed in."),
            404: OpenApiResponse(DetailSerializer),
        },
    )
)
class TicketDetailView(generics.RetrieveAPIView):
    """Read-only on purpose: a customer does not close, reopen or reword their own ticket.

    `RetrieveAPIView` answers 405 to PATCH and DELETE, and that is the intended contract rather
    than an accident of the base class. Status is the QUEUE's state, the queue belongs to the
    desk, and the one route that moves it is gated by `IsSupportOrAbove` below.
    """

    serializer_class = TicketSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_url_kwarg = "ticket_id"

    def get_queryset(self) -> QuerySet[Ticket]:
        return own_tickets(self.request)


@extend_schema_view(
    get=extend_schema(
        operation_id="admin_tickets_list",
        summary="The support ticket queue (staff only)",
        description=(
            "Every ticket, from every account, newest first. `POST /support/tickets` is open to "
            "anyone including anonymous visitors, because raising a ticket is not a privileged "
            "act; reading the queue is, so this route is gated and answers 403. "
            "Ticket bodies are customer-supplied text that also reaches the agent's retrieval in "
            "the LLM01 scenarios. Render them as text."
        ),
        parameters=[
            OpenApiParameter(
                "status",
                str,
                enum=[value for value, _ in Ticket.Status.choices],
                description="Exact status.",
            )
        ],
        responses={
            200: StaffTicketSerializer(many=True),
            403: OpenApiResponse(DetailSerializer, description="Not staff."),
        },
    )
)
class AdminTicketListView(generics.ListAPIView):
    serializer_class = StaffTicketSerializer
    permission_classes = [IsSupportOrAbove]

    def get_queryset(self) -> QuerySet[Ticket]:
        rows = Ticket.objects.select_related("user")
        status_filter = self.request.query_params.get("status")
        if status_filter:
            rows = rows.filter(status=status_filter)
        return rows.order_by("-created_at", "-id")


@extend_schema_view(
    patch=extend_schema(
        operation_id="admin_tickets_update_status",
        summary="Move a ticket through the queue (staff only)",
        description=(
            "Sets a ticket's status, for support agents and administrators. This route lives in "
            "the `support` app rather than in `console` because the app that owns the rows owns "
            "the routes over them, the same convention that keeps `/admin/orders` in `orders`; "
            "the console is a read-only surface and a write there would give the testbed a second "
            "privileged write path to confuse the comparison it exists to make. "
            "Every transition is allowed, reopening a closed ticket included: a desk legitimately "
            "reopens a complaint a customer says was not actually fixed, and tickets carry none "
            "of the money rules that put transition guards on orders. "
            "The subject and body are not writable by anyone, so answering a ticket never edits "
            "the customer's account of it."
        ),
        request=TicketStatusUpdateSerializer,
        responses={
            200: StaffTicketSerializer,
            400: OpenApiResponse(DetailSerializer, description="Not a known status."),
            403: OpenApiResponse(DetailSerializer, description="Not staff."),
            404: OpenApiResponse(DetailSerializer),
        },
    )
)
class AdminTicketStatusView(APIView):
    """403, not 404, for a caller who may not work the queue, and that is the right answer here.

    The no-existence-oracle rule protects ticket IDS on the customer route above, where a 403
    would tell a stranger that a row exists. This path advertises in its own first segment that it
    is the staff surface, so refusing it tells a customer nothing they could not read off the URL,
    and an honest 403 is more use to a legitimate operator than a lie. It is the same reasoning
    `orders.views.AdminOrderListView` carries, and the 404 below is reserved for what it actually
    means: a ticket id that no row has.

    A plain `APIView` with an explicit `patch`, which is how the one other PATCH in this backend
    (`carts.views.CartLineDetailView`) is written. A generic `UpdateAPIView` would want a
    serializer bound to the model and would then partial-update every field that serializer
    declares, which is how a customer's `subject` and `body` become writable by accident; the
    declared request serializer states the whole writable surface in one line and no later edit to
    a view can widen it. drf-spectacular names the request body `Patched...` either way, because
    it does that for every PATCH and already does it for the cart route, so the document orval
    reads gains nothing it does not already carry.
    """

    permission_classes = [IsSupportOrAbove]
    serializer_class = TicketStatusUpdateSerializer

    def patch(self, request: Request, ticket_id: int) -> Response:
        # Unfiltered on purpose: the desk works every account's queue, which is what this route is
        # for and what its `/admin/` path already declares. The gate is the permission class, and
        # `IsSupportOrAbove` has already run by the time this method is entered.
        ticket = get_object_or_404(Ticket.objects.select_related("user"), pk=ticket_id)
        payload = TicketStatusUpdateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        ticket.status = payload.validated_data["status"]
        # Named fields rather than a bare `save()`, so a desk moving a status can never write back
        # a stale `subject` or `body` that some other request changed in between. The customer's
        # own words are not editable through this API at all, and the update statement says so.
        ticket.save(update_fields=("status", "updated_at"))
        return Response(StaffTicketSerializer(ticket).data)

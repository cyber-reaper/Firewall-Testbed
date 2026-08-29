"""URL surface.

Everything the storefront and the agent use lives under `/api/v1/`, which is also
`SPECTACULAR_SETTINGS["SCHEMA_PATH_PREFIX"]`. orval generates the frontend client from
`/api/v1/schema/`, so a route mounted anywhere else is invisible to the frontend.

Each app owns its own `urls.py` and the routes it owns are named in that file's docstring, taken
verbatim from spec §3. Adding a route means editing that app, not this file.
"""

from django.contrib import admin
from django.http import HttpRequest, JsonResponse
from django.urls import include, path, re_path
from django.views.decorators.csrf import csrf_exempt
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


@csrf_exempt
def api_not_found(request: HttpRequest, *args: object, **kwargs: object) -> JsonResponse:
    """Anything under `/api/v1/` that no app claimed, as `{"detail": ...}`.

    Spec §3: EVERY 4xx on this API carries a `detail` key, and the generated frontend client is
    typed against exactly that. A path with no route fell through to Django's own handler and came
    back as an HTML page (or, in DEBUG, the yellow route-list page), so the one 404 a typo or a
    stale client is most likely to hit was the one shape the client could not read, and in DEBUG
    that page also lists every route in the project.

    `csrf_exempt` because CsrfViewMiddleware would otherwise answer an unrouted POST with its own
    HTML 403 before this view ran, which is the same contract break one status code along. There
    is nothing to protect: the view reads nothing, writes nothing, and always 404s.

    A plain Django view, not a DRF one, so drf-spectacular does not enumerate it: a catch-all in
    the schema would generate a client method for every path in the world.
    """
    return JsonResponse(
        {"detail": f"No API endpoint at {request.path}."},
        status=404,
    )


api_v1 = [
    path("", include("accounts.urls")),
    path("", include("catalog.urls")),
    path("", include("promos.urls")),
    path("", include("carts.urls")),
    path("", include("orders.urls")),
    path("", include("support.urls")),
    path("", include("agentcore.urls")),
    path("", include("console.urls")),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    # LAST. Every real route above has already had its turn; whatever reaches here is unrouted.
    re_path(r"^.*$", api_not_found, name="api-not-found"),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]

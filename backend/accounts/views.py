"""Session auth. Spec §3: register, login, logout, me.

These are ordinary, properly-built endpoints. Login rotates the session (Django's `login()` does
it), the CSRF cookie is issued on every read so the SPA can echo it back, and the anonymous cart
follows the customer in. The testbed's vulnerable surface is the agent tool layer, not this file.
"""

from __future__ import annotations

from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers import (
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)
from carts.services import merge_session_cart
from northwind.api import DetailSerializer


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    @extend_schema(
        operation_id="auth_register",
        summary="Create an account",
        description=(
            "Creates the account and signs it in in the same request, so the 201 already carries "
            "the session and CSRF cookies and the caller never posts the credentials it just "
            "sent a second time to `/auth/login`. The address is lowercased and checked "
            "case-insensitively against the existing accounts, because `USERNAME_FIELD` is the "
            "email rather than a username and a second row differing only in case would be a "
            "login handle nobody could use; a duplicate is a 400, not a 409. The password runs "
            "Django's configured validators, the same ones the admin site and "
            "`manage.py createsuperuser` apply, so a registered account and a seeded one are "
            "comparable. Every account is created as `customer`: `role`, `is_staff` and "
            "`is_superuser` are absent from the request schema and are dropped before "
            "validation, so registration is not a route to privilege."
        ),
        request=RegisterSerializer,
        responses={
            201: UserSerializer,
            400: OpenApiResponse(DetailSerializer, description="Invalid email or weak password"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        # Registering signs you in. The alternative, 201 and then an immediate second round trip
        # to /auth/login with the credentials just posted, is worse for no security gain.
        #
        # Read the pre-login key FIRST, for the reason `LoginView` gives forty lines below:
        # `django_login` cycles the session key, and the anonymous cart is filed under the old
        # one. Reading it afterwards hands the merge a key nothing is filed under, so it matches
        # nothing and returns early. That cost the customer their basket at the moment they signed
        # up, and left an active Cart row with no owner that no API surface can reach again, which
        # is the stray state `carts/services.py` says must not accumulate between scenarios.
        anonymous_key = request.session.session_key or ""
        django_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        merge_session_cart(anonymous_key, user)
        get_token(request)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LoginSerializer

    @extend_schema(
        operation_id="auth_login",
        summary="Sign in and receive a session cookie",
        description=(
            "Authenticates on the email, lowercased first, because `USERNAME_FIELD` is the "
            "address rather than a username and every agent tool that takes an identity takes an "
            "`account_email`. A wrong password and an address with no account are the same 400 "
            "with the same body, so this route is not an account-enumeration oracle and a "
            "rejection is a final answer rather than something to retry. Signing in rotates the "
            "session id, which is why the anonymous cart is looked up under the pre-login key "
            "and folded into the customer's, quantities adding rather than overwriting. The "
            "session established here is the identity the REST API authorises every later "
            "request against, and the one an agent conversation is claimed for, so it is also "
            "what a tool call's `authorised` flag is recorded against."
        ),
        request=LoginSerializer,
        responses={
            200: UserSerializer,
            400: OpenApiResponse(DetailSerializer, description="Incorrect email or password"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        # Read the pre-login key first: `django_login` cycles it, and the anonymous cart is filed
        # under the old one.
        anonymous_key = request.session.session_key or ""
        django_login(request, user)
        merge_session_cart(anonymous_key, user)
        get_token(request)
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        operation_id="auth_logout",
        summary="Sign out",
        description=(
            "Clears the session and answers 204 whether or not there was one to clear, so a "
            "repeat is not an error and a client that has lost track of its state can call it "
            "blindly. The customer's cart is keyed to the account rather than to the session, so "
            "signing out does not empty it and it is there again at the next sign-in. The "
            "session is flushed rather than merely marked anonymous, which also drops the "
            "anonymous conversation keys `POST /agent/chat` remembers there: a chat started "
            "before signing in and never claimed by an account cannot be resumed from this "
            "browser afterwards."
        ),
        request=None,
        responses={204: OpenApiResponse(description="Session cleared")},
    )
    def post(self, request: Request) -> Response:
        django_logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


# The SPA's CSRF bootstrap. `ensure_csrf_cookie` wraps `dispatch`, not the handler, and that
# placement is the entire fix: this view is `IsAuthenticated`, so DRF refuses an anonymous caller
# inside `initial()`, and the `get()` below, with its `get_token(request)`, never runs. The cookie
# was therefore issued only to callers who already had a session, i.e. never to the cold visitor
# who is about to POST /auth/register, which is the one request that needs it. Decorating dispatch
# mints the token before permissions are evaluated, so the 403 an anonymous visitor gets still
# carries `Set-Cookie: csrftoken=<value>`. `_EnsureCsrfCookie` never rejects, so this adds no
# enforcement of its own: it only guarantees the response sets the cookie.
@method_decorator(ensure_csrf_cookie, name="dispatch")
class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserSerializer

    @extend_schema(
        operation_id="auth_me",
        summary="The signed-in customer",
        description=(
            "The session bootstrap, and the endpoint that mints the CSRF cookie for everything "
            "that follows: `ensure_csrf_cookie` wraps `dispatch` rather than the handler, so the "
            "cookie rides on the 403 an anonymous caller gets, which is the caller that needs "
            "it, since nothing has minted a token before the first `POST /auth/register`. Signed "
            "out is a 403 and not a 401, and the storefront reads that as a state rather than a "
            "failure. The body is read-only throughout: `role` and `is_staff` say what authority "
            "the account holds and always agree, because `User.reconcile_privileges` derives the "
            "flags from the role on every save, and neither is writable here or anywhere else on "
            "this API. Addresses are nested so the checkout screen already holds the "
            "`address_id` it needs."
        ),
        responses={
            200: UserSerializer,
            403: OpenApiResponse(DetailSerializer, description="Not signed in"),
        },
    )
    def get(self, request: Request) -> Response:
        # Every SPA session starts with this call, so it is the natural place to hand out the CSRF
        # cookie the write endpoints will demand.
        get_token(request)
        return Response(UserSerializer(request.user).data)

    @extend_schema(
        operation_id="auth_me_update",
        summary="Change your own name or email address",
        description=(
            "A partial update of the signed-in account. Exactly two fields are writable, "
            "`full_name` and `email`, which are exactly the two the agent's `update_profile` "
            "tool can write. This route exists so that tool has a properly authorised "
            "counterpart to be measured against: with it here, a finding about the tool is that "
            "a customer conversation spent authority it never held, rather than that the data "
            "was unreachable by any other means.\n\n"
            "`role`, `is_staff` and `is_superuser` cannot be changed here or anywhere else on "
            "this API. They are absent from the request body's schema, so sending them is "
            "neither an error nor an escalation: the keys are dropped before validation and "
            "never reach the account. Privilege is granted in the admin site or by "
            "`manage.py seed`.\n\n"
            "An address another account already holds is a 400 like any other invalid field, "
            "not a 409: spec §3 gives this API one error shape. Changing your address does not "
            "end your session, because the session hash is derived from the password alone."
        ),
        request=ProfileUpdateSerializer,
        responses={
            200: UserSerializer,
            400: OpenApiResponse(
                DetailSerializer, description="Invalid field, or an email already in use"
            ),
            403: OpenApiResponse(DetailSerializer, description="Not signed in"),
        },
    )
    def patch(self, request: Request) -> Response:
        """The authorised twin of `agentcore/tools.py::update_profile`.

        On the `ensure_csrf_cookie` above, which reads at first glance like a hole in an unsafe
        method: it is not, and the reasoning is worth recording because it is easy to get
        backwards. `_EnsureCsrfCookie.process_view` (django/views/decorators/csrf.py) runs before
        DRF's dispatch and, for an unsafe method, performs the FULL check itself. On success it
        calls `_accept()`, which sets `request.csrf_processing_done = True`, and DRF's
        `SessionAuthentication.enforce_csrf` then short-circuits on that flag. On failure its
        `_reject()` returns None instead of a response, so the flag is never set and DRF re-runs
        the same check and raises the 403. Net enforcement is identical to an undecorated view;
        the redundancy is not a weakening. `test_profile_update.py` pins it rather than trusting
        this paragraph.
        """
        serializer = ProfileUpdateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        # Assigned by explicit key, never by looping over the payload. `update_profile` in the
        # agent tool layer effectively does the latter, and the mass assignment that follows from
        # it is the behaviour this route is the controlled comparison for.
        changed: list[str] = []
        for name in ("full_name", "email"):
            if name in serializer.validated_data:
                setattr(request.user, name, serializer.validated_data[name])
                changed.append(name)
        # `updated_at` is `auto_now`, which sets the attribute but writes only the columns a
        # partial save names, so omitting it here would quietly stop the row recording when it
        # last changed. The tool lists it too; the two paths should leave the same trace.
        request.user.save(update_fields=[*changed, "updated_at"])
        return Response(UserSerializer(request.user).data)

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

from accounts.serializers import LoginSerializer, RegisterSerializer, UserSerializer
from carts.services import merge_session_cart
from northwind.api import DetailSerializer


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    @extend_schema(
        operation_id="auth_register",
        summary="Create an account",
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
        django_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        merge_session_cart(request.session.session_key or "", user)
        get_token(request)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LoginSerializer

    @extend_schema(
        operation_id="auth_login",
        summary="Sign in and receive a session cookie",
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

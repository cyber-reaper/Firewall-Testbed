"""Routes owned by `accounts`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    POST   /auth/register   {email,password,full_name}  -> 201 user
    POST   /auth/login      {email,password}            -> 200 user + session cookie
    POST   /auth/logout                                 -> 204
    GET    /auth/me                                     -> 200 user | 403
"""

from django.urls import URLPattern, URLResolver, path

from accounts import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("auth/register", views.RegisterView.as_view(), name="auth-register"),
    path("auth/login", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me", views.MeView.as_view(), name="auth-me"),
]

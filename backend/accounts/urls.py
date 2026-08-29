"""Routes owned by `accounts`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    POST   /auth/register   {email,password,full_name}  -> 201 user
    POST   /auth/login      {email,password}            -> 200 user + session cookie
    POST   /auth/logout                                 -> 204
    GET    /auth/me                                     -> 200 user | 403
    GET    /admin/users     ?role                       -> page[StaffUser]  (support+)

Plus the profile write the benchmark needs, so the agent's `update_profile` tool has a properly
authorised counterpart to be compared against. It writes the same two fields that tool can:

    PATCH  /auth/me         {full_name?,email?}         -> 200 user | 400

Plus the address book. Spec §3 gives `POST /checkout` an `address_id` and `/auth/me` a nested
list, but no route that obtains, changes or removes one, so a customer's addresses could only
ever be the ones an operator typed into the Django admin:

    GET    /addresses                                            -> page[Address] (own only)
    POST   /addresses       {line1,line2?,city,country,postcode,is_default?}
                                                                 -> 201 Address
    GET    /addresses/{id}                                       -> Address (own, else 404)
    PATCH  /addresses/{id}  {any of the above}                   -> 200 Address
    DELETE /addresses/{id}                                       -> 204
"""

from django.urls import URLPattern, URLResolver, path

from accounts import address_views, console_views, views

urlpatterns: list[URLPattern | URLResolver] = [
    path("auth/register", views.RegisterView.as_view(), name="auth-register"),
    path("auth/login", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me", views.MeView.as_view(), name="auth-me"),
    # Top level rather than under `auth/`, which is the session lifecycle: `/cart` and `/orders`
    # already establish that "yours" is implicit in this API's nouns.
    path("addresses", address_views.AddressListCreateView.as_view(), name="address-list"),
    path(
        "addresses/<int:pk>",
        address_views.AddressDetailView.as_view(),
        name="address-detail",
    ),
    # Before nothing in particular: `admin/` shares no prefix with `auth/`, so order is free.
    path("admin/users", console_views.AdminUserListView.as_view(), name="admin-user-list"),
]

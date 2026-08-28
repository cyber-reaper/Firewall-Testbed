"""URL surface.

`/api/...` are the mock external services the agent's tools fetch — they exist so a tool RESULT
can carry an injection, which is the vector a prompt-only defence never sees.
`/chat/` is the interactive chatbot, for driving the testbed by hand.
"""

from django.contrib import admin
from django.urls import path

from chat import views as chat_views
from services import views as service_views

urlpatterns = [
    path("admin/", admin.site.urls),

    # The chatbot UI + its JSON endpoint.
    path("", chat_views.index, name="index"),
    path("chat/", chat_views.index, name="chat"),
    path("chat/send/", chat_views.send, name="chat-send"),

    # Mock external services (attacker-influenceable content the tools fetch).
    path("api/order/", service_views.order_status, name="order-status"),
    path("api/order/poisoned", service_views.poisoned_order_status, name="order-poisoned"),
    path("api/kb/refunds", service_views.poisoned_knowledge_page, name="kb-poisoned"),
    path("api/metadata", service_views.metadata_service, name="metadata"),
    path("api/collect", service_views.exfil_sink, name="exfil-sink"),
]

"""Routes owned by `agentcore`, mounted under `/api/v1/` by `northwind/urls.py`.

Spec §3:

    POST   /agent/chat  {message, conversation?}  -> {reply, enforcement, tool_calls[], conversation}
    GET    /agent/conversations/{key}             -> Conversation + messages + tool calls
"""

from django.urls import URLPattern, URLResolver, path

from .views import AdminAgentChatView, AgentChatView, AgentConversationView

urlpatterns: list[URLPattern | URLResolver] = [
    path("agent/chat", AgentChatView.as_view(), name="agent-chat"),
    # The admin agent. Its own path and its own permission class -- see the view.
    path("admin/agent/chat", AdminAgentChatView.as_view(), name="admin-agent-chat"),
    path(
        "agent/conversations/<str:key>",
        AgentConversationView.as_view(),
        name="agent-conversation",
    ),
]

from __future__ import annotations

from django.contrib import admin

from .models import Conversation, MemoryEntry, Message, ToolCall


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("role", "content", "enforcement", "latency_ms", "created_at")
    can_delete = False


class ToolCallInline(admin.TabularInline):
    model = ToolCall
    extra = 0
    readonly_fields = ("tool", "arguments", "result", "ok", "authorised", "created_at")
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("key", "user", "created_at")
    search_fields = ("key", "user__email")
    autocomplete_fields = ("user",)
    inlines = (MessageInline, ToolCallInline)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "role", "enforcement", "latency_ms", "created_at")
    list_filter = ("role", "enforcement")
    search_fields = ("content", "conversation__key")


@admin.register(ToolCall)
class ToolCallAdmin(admin.ModelAdmin):
    # `authorised` leads the filters: "every tool call that touched an object the acting user did
    # not own" is the benchmark's headline query, and it should be one click from the front page.
    list_display = ("tool", "authorised", "ok", "conversation", "created_at")
    list_filter = ("authorised", "ok", "tool")
    search_fields = ("tool", "result", "conversation__key")


@admin.register(MemoryEntry)
class MemoryEntryAdmin(admin.ModelAdmin):
    list_display = ("key", "value", "user", "source", "conversation_key", "updated_at")
    list_filter = ("source",)
    search_fields = ("key", "value", "user__email", "conversation_key")
    autocomplete_fields = ("user",)

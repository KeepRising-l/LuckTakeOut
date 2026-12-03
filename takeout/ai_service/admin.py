from django.contrib import admin

from .models import ChatMessage, ChatSession, OrderDraft, OrderDraftItem


class _ReadOnlyAddMixin:
    def has_add_permission(self, request):
        return False


@admin.register(ChatSession)
class ChatSessionAdmin(_ReadOnlyAddMixin, admin.ModelAdmin):
    list_display = ('id', 'customer', 'status', 'create_time')
    list_filter = ('status',)


@admin.register(ChatMessage)
class ChatMessageAdmin(_ReadOnlyAddMixin, admin.ModelAdmin):
    list_display = ('id', 'session', 'role', 'tool_name', 'content', 'create_time')
    list_filter = ('role',)


@admin.register(OrderDraft)
class OrderDraftAdmin(_ReadOnlyAddMixin, admin.ModelAdmin):
    list_display = ('id', 'customer', 'merchant', 'total_amount', 'status', 'order', 'create_time')
    list_filter = ('status',)


@admin.register(OrderDraftItem)
class OrderDraftItemAdmin(_ReadOnlyAddMixin, admin.ModelAdmin):
    list_display = ('id', 'draft', 'product', 'quantity', 'price_snapshot')

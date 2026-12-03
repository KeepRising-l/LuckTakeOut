from django.contrib import admin

from .models import PaymentRecord, RefundRecord


@admin.register(PaymentRecord)
class PaymentRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'amount', 'method', 'status', 'pay_time')
    list_filter = ('status', 'method')

    def has_add_permission(self, request):
        return False


@admin.register(RefundRecord)
class RefundRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'amount', 'status', 'reason', 'review_time', 'create_time')
    list_filter = ('status',)
    search_fields = ('reason',)

    def has_add_permission(self, request):
        return False

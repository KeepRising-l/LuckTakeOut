from django.contrib import admin, messages

from platform_ops.models import OperationLog

from .models import MerchantCategory, MerchantInfo


@admin.register(MerchantCategory)
class MerchantCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'sort')
    search_fields = ('name',)


@admin.action(description='通过所选商户入驻审核')
def approve_merchants(modeladmin, request, queryset):
    updated = 0
    for m in queryset:
        before = m.status
        if before != MerchantInfo.STATUS_APPROVED:
            m.status = MerchantInfo.STATUS_APPROVED
            m.save(update_fields=['status'])
            OperationLog.objects.create(
                actor_id=request.user.id,
                actor_role='platform',
                action='merchant_audit',
                target_type='merchant',
                target_id=m.id,
                detail=f'status {before} -> {m.status}',
                result='success',
            )
            updated += 1
    modeladmin.message_user(request, f'已通过 {updated} 家商户的入驻审核', level=messages.SUCCESS)


@admin.action(description='驳回所选商户入驻审核')
def reject_merchants(modeladmin, request, queryset):
    updated = 0
    for m in queryset:
        before = m.status
        if before != MerchantInfo.STATUS_REJECTED:
            m.status = MerchantInfo.STATUS_REJECTED
            m.save(update_fields=['status'])
            OperationLog.objects.create(
                actor_id=request.user.id,
                actor_role='platform',
                action='merchant_audit',
                target_type='merchant',
                target_id=m.id,
                detail=f'status {before} -> {m.status}',
                result='success',
            )
            updated += 1
    modeladmin.message_user(request, f'已驳回 {updated} 家商户的入驻申请', level=messages.WARNING)


@admin.register(MerchantInfo)
class MerchantInfoAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'phone', 'status', 'is_open', 'create_time')
    list_filter = ('status', 'is_open', 'category')
    search_fields = ('name', 'phone')
    actions = (approve_merchants, reject_merchants)

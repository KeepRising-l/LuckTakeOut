from django.contrib import admin

from .models import Notification, OperationLog

admin.site.site_header = 'LuckTakeOut · 食集运营后台'
admin.site.site_title = 'LuckTakeOut 运营工作台'
admin.site.index_title = '平台运营总览'


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'actor_id', 'actor_role', 'action', 'target_type', 'target_id', 'result', 'create_time',
    )
    list_filter = ('actor_role', 'action')
    search_fields = ('action', 'target_type')
    readonly_fields = ('create_time',)

    def has_add_permission(self, request):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id', 'to_user', 'title', 'type', 'is_read', 'create_time')
    list_filter = ('type', 'is_read')
    search_fields = ('title',)

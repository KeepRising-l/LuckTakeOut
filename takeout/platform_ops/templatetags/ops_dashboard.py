"""平台运营后台首页与侧边栏统计模板标签。"""

from django import template
from django.db.models import Sum

from ai_service.models import OrderDraft
from delivery.models import Rider
from merchant.models import MerchantInfo
from order.models import OrderInfo
from platform_ops.models import Notification, OperationLog
from product.models import ProductInfo
from review.models import Review
from user.models import UserInfo

register = template.Library()

STATUS_LABELS = {
    10: ('待支付', 'warn'),
    20: ('已支付', 'info'),
    30: ('待接单', 'info'),
    40: ('配送中', 'info'),
    50: ('已完成', 'ok'),
    60: ('已取消', 'muted'),
    70: ('退款中', 'danger'),
    80: ('已退款', 'muted'),
}


@register.simple_tag
def get_platform_stats():
    revenue = (
        OrderInfo.objects.filter(status__in=[20, 30, 40, 50])
        .aggregate(s=Sum('pay_amount'))['s']
        or 0
    )
    recent_orders = []
    for o in OrderInfo.objects.select_related('merchant', 'user').order_by('-id')[:6]:
        label, tone = STATUS_LABELS.get(o.status, (str(o.status), 'muted'))
        recent_orders.append({
            'id': o.id,
            'order_no': o.order_no,
            'merchant_name': o.merchant.name if o.merchant else '-',
            'customer_name': o.user.nickname if o.user else '-',
            'pay_amount': f'{float(o.pay_amount):.2f}',
            'status_label': label,
            'status_tone': tone,
            'create_time': o.create_time,
        })

    return {
        'merchant_count': MerchantInfo.objects.count(),
        'pending_merchant_count': MerchantInfo.objects.filter(status=MerchantInfo.STATUS_PENDING).count(),
        'approved_merchant_count': MerchantInfo.objects.filter(status=MerchantInfo.STATUS_APPROVED).count(),
        'user_count': UserInfo.objects.count(),
        'rider_count': Rider.objects.count(),
        'order_count': OrderInfo.objects.count(),
        'refunding_count': OrderInfo.objects.filter(status=OrderInfo.STATUS_REFUNDING).count(),
        'product_count': ProductInfo.objects.count(),
        'review_count': Review.objects.count(),
        'draft_count': OrderDraft.objects.count(),
        'unread_notif_count': Notification.objects.filter(is_read=False).count(),
        'revenue': f'{float(revenue):.2f}',
        'ai_log_count': OperationLog.objects.filter(actor_role='ai').count(),
        'recent_orders': recent_orders,
        'recent_ai_logs': list(
            OperationLog.objects.filter(actor_role='ai').order_by('-id')[:6]
        ),
    }

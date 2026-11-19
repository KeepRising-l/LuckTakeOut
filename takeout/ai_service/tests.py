"""AI 点餐助手的作用域与审计测试。

覆盖：四个接口的登录要求、会话以登录顾客为归属、跨顾客访问会话与草稿被拒、
审计记录的操作者非空。
"""

import json
import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from common.auth import make_token
from merchant.models import MerchantInfo
from order.models import OrderInfo, OrderItem
from payment.models import RefundRecord
from platform_ops.models import OperationLog
from product.models import ProductInfo
from review.models import Review
from user.models import UserInfo

from .models import ChatSession, OrderDraft, OrderDraftItem
from .recommend import build_profile, build_reorder, recommend_dishes
from .tools import execute_tool


def make_customer(username, nickname, phone):
    auth_user = User.objects.create_user(username=username, password='pw123456')
    info = UserInfo.objects.create(auth_user=auth_user, nickname=nickname, phone=phone)
    return auth_user, info


def make_merchant(username, name):
    auth_user = User.objects.create_user(username=username, password='pw123456')
    return MerchantInfo.objects.create(auth_user=auth_user, name=name, status=20)


class AiEndpointAuthTest(TestCase):
    """四个接口都必须要求登录。"""

    def setUp(self):
        self.auth_user, self.customer = make_customer('ai_c1', '顾客一', '13800000001')

    def test_endpoints_reject_anonymous(self):
        cases = [
            ('post', '/api/v1/ai/session', {}),
            ('post', '/api/v1/ai/chat', {'sessionId': 1, 'message': '你好'}),
            ('get', '/api/v1/ai/drafts/1', None),
            ('post', '/api/v1/ai/drafts/1/confirm', {}),
        ]
        for method, url, payload in cases:
            with self.subTest(url=url):
                client_method = getattr(self.client, method)
                resp = client_method(url, data=payload)
                self.assertEqual(resp.status_code, 401)
                self.assertEqual(resp.json()['code'], 'A0401')
        self.assertEqual(ChatSession.objects.count(), 0)

    def test_authorized_request_passes(self):
        token = make_token(self.auth_user)
        resp = self.client.post(
            '/api/v1/ai/session', data={},
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['code'], '00000')
        self.assertEqual(ChatSession.objects.count(), 1)


class AiSessionScopeTest(TestCase):
    """会话与草稿的作用域是当前登录的顾客。"""

    def setUp(self):
        self.a_user, self.a_info = make_customer('ai_a', '顾客A', '13800000002')
        self.b_user, self.b_info = make_customer('ai_b', '顾客B', '13800000003')
        self.merchant = make_merchant('ai_shop', '测试商户')
        self.token_a = make_token(self.a_user)
        self.token_b = make_token(self.b_user)

    def _post(self, url, payload, token):
        return self.client.post(
            url, data=json.dumps(payload), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )

    def test_session_belongs_to_logged_in_customer(self):
        resp = self._post('/api/v1/ai/session', {'customerId': self.b_info.id}, self.token_a)
        self.assertEqual(resp.json()['code'], '00000')
        session = ChatSession.objects.latest('id')
        self.assertEqual(session.customer_id, self.a_info.id)

    def test_chat_rejects_other_customers_session(self):
        session = ChatSession.objects.create(customer=self.a_info, status=10)
        resp = self._post('/api/v1/ai/chat', {'sessionId': session.id, 'message': '你好'}, self.token_b)
        body = resp.json()
        self.assertNotEqual(body['code'], '00000')
        self.assertIn('会话不存在', body['info'])

    def test_draft_detail_rejects_other_customers_draft(self):
        draft = OrderDraft.objects.create(
            customer=self.a_info, merchant=self.merchant, total_amount=0,
        )
        resp = self.client.get(
            f'/api/v1/ai/drafts/{draft.id}', HTTP_AUTHORIZATION=f'Bearer {self.token_b}',
        )
        body = resp.json()
        self.assertNotEqual(body['code'], '00000')
        self.assertIn('草稿不存在', body['info'])

    def test_draft_confirm_rejects_other_customers_draft(self):
        draft = OrderDraft.objects.create(
            customer=self.a_info, merchant=self.merchant, total_amount=0,
        )
        resp = self._post(f'/api/v1/ai/drafts/{draft.id}/confirm', {}, self.token_b)
        body = resp.json()
        self.assertNotEqual(body['code'], '00000')
        self.assertIn('草稿不存在', body['info'])
        draft.refresh_from_db()
        self.assertEqual(draft.status, OrderDraft.STATUS_PENDING)


class AiAuditTest(TestCase):
    """工具调用的审计记录里，操作者标识不再是空的。"""

    def setUp(self):
        _, self.customer = make_customer('ai_audit', '顾客审计', '13800000004')
        self.session = ChatSession.objects.create(customer=self.customer, status=10)

    def test_audit_records_customer_as_actor(self):
        execute_tool('search_merchant', {'keyword': ''}, self.session)
        log = OperationLog.objects.latest('id')
        self.assertEqual(log.actor_id, self.customer.id)
        self.assertEqual(log.actor_role, 'ai')
        self.assertEqual(log.action, 'search_merchant')


class AiToolGuardTest(TestCase):
    """工具参数异常时的兜底：草稿过滤不可售/非法数量，评价查重与评分钳制。"""

    def setUp(self):
        self.auth_user, self.customer = make_customer('ai_guard', '守卫顾客', '13800000021')
        self.session = ChatSession.objects.create(customer=self.customer, status=10)
        self.merchant = make_merchant('ai_guard_shop', '测试商户')
        self.p_ok = ProductInfo.objects.create(
            merchant=self.merchant, name='可点菜品', price=Decimal('10.00'), stock=5, status=10,
        )
        self.p_off = ProductInfo.objects.create(
            merchant=self.merchant, name='下架菜品', price=Decimal('10.00'), stock=5, status=20,
        )

    def test_create_draft_skips_offline_and_bad_quantity(self):
        result = execute_tool('create_draft', {
            'merchant_id': self.merchant.id,
            'items': [
                {'product_id': self.p_ok.id, 'quantity': 2},
                {'product_id': self.p_off.id, 'quantity': 1},
                {'product_id': self.p_ok.id, 'quantity': -3},
                {'product_id': self.p_ok.id, 'quantity': 'abc'},
            ],
        }, self.session)
        draft = OrderDraft.objects.get(id=result['draftId'])
        self.assertEqual(list(draft.items.values_list('quantity', flat=True)), [2])

    def test_create_draft_all_invalid_returns_error(self):
        result = execute_tool('create_draft', {
            'merchant_id': self.merchant.id,
            'items': [{'product_id': self.p_off.id, 'quantity': 1}],
        }, self.session)
        self.assertIn('error', result)
        self.assertEqual(OrderDraft.objects.count(), 0)

    def test_confirm_rejects_negative_quantity_draft(self):
        draft = OrderDraft.objects.create(
            session=self.session, customer=self.customer, merchant=self.merchant,
            total_amount=Decimal('-10'), status=OrderDraft.STATUS_PENDING,
        )
        OrderDraftItem.objects.create(
            draft=draft, product=self.p_ok, quantity=-1, price_snapshot=self.p_ok.price,
        )
        resp = self.client.post(
            f'/api/v1/ai/drafts/{draft.id}/confirm', data='{}', content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {make_token(self.auth_user)}',
        )
        self.assertIn('数量非法', resp.json()['info'])

    def test_create_draft_carries_remark_to_order(self):
        """对话中的备注经 create_draft 落到草稿，确认后写入正式订单。"""
        result = execute_tool('create_draft', {
            'merchant_id': self.merchant.id,
            'items': [{'product_id': self.p_ok.id, 'quantity': 1}],
            'remark': '多加醋，不要香菜',
        }, self.session)
        draft = OrderDraft.objects.get(id=result['draftId'])
        self.assertEqual(draft.remark, '多加醋，不要香菜')
        resp = self.client.post(
            f'/api/v1/ai/drafts/{draft.id}/confirm', data='{}',
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {make_token(self.auth_user)}',
        )
        self.assertEqual(resp.json()['code'], '00000')
        order = OrderInfo.objects.get(order_no=resp.json()['data']['orderNo'])
        self.assertEqual(order.remark, '多加醋，不要香菜')

    def test_confirm_rejects_closed_merchant(self):
        """AI 草稿确认也必须遵守商家营业状态，不能绕过人工下单的拦截。"""
        self.merchant.is_open = False
        self.merchant.save(update_fields=['is_open'])
        draft = OrderDraft.objects.create(
            session=self.session, customer=self.customer, merchant=self.merchant,
            total_amount=Decimal('10'), status=OrderDraft.STATUS_PENDING,
        )
        OrderDraftItem.objects.create(
            draft=draft, product=self.p_ok, quantity=1, price_snapshot=self.p_ok.price,
        )
        resp = self.client.post(
            f'/api/v1/ai/drafts/{draft.id}/confirm', data='{}', content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {make_token(self.auth_user)}',
        )
        self.assertNotEqual(resp.json()['code'], '00000')
        self.assertIn('休息', resp.json()['info'])
        self.assertEqual(OrderInfo.objects.count(), 0)
        self.p_ok.refresh_from_db()
        self.assertEqual(self.p_ok.stock, 5)
        draft.refresh_from_db()
        self.assertEqual(draft.status, OrderDraft.STATUS_PENDING)

    def test_submit_review_clamps_rating_and_rejects_duplicate(self):
        order = OrderInfo.objects.create(
            order_no='AIGUARD01', user=self.customer, merchant=self.merchant,
            address_snapshot='测试地址', total_amount=10, delivery_fee=Decimal('2.00'),
            pay_amount=12, status=OrderInfo.STATUS_FINISHED,
        )
        first = execute_tool('submit_review', {'order_id': order.id, 'rating': 99}, self.session)
        self.assertTrue(first['ok'])
        review = Review.objects.get(order=order)
        self.assertEqual(review.rating, 5)
        second = execute_tool('submit_review', {'order_id': order.id, 'rating': 3}, self.session)
        self.assertFalse(second['ok'])
        self.assertIn('已评价过', second['message'])
        self.assertEqual(Review.objects.filter(order=order).count(), 1)


class AiRefundToolTest(TestCase):
    """AI 工具申请退款：状态校验、重复拦截与人工路径同口径。"""

    def setUp(self):
        self.auth_user, self.customer = make_customer('ai_ref', '退款顾客', '13800000031')
        self.session = ChatSession.objects.create(customer=self.customer, status=10)
        self.merchant = make_merchant('ai_ref_shop', '退款商户')
        self.order = OrderInfo.objects.create(
            order_no='AIREFUND01', user=self.customer, merchant=self.merchant,
            address_snapshot='测试地址', total_amount=10, delivery_fee=Decimal('2.00'),
            pay_amount=12, status=OrderInfo.STATUS_PAID,
        )

    def test_apply_refund_success(self):
        result = execute_tool(
            'apply_refund', {'order_id': self.order.id, 'reason': '不想要了'}, self.session,
        )
        self.assertTrue(result['ok'])
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, OrderInfo.STATUS_REFUNDING)
        refund = self.order.refunds.latest('id')
        self.assertEqual(refund.status, RefundRecord.STATUS_PENDING)
        self.assertEqual(refund.reason, '不想要了')
        self.assertEqual(refund.from_status, OrderInfo.STATUS_PAID)

    def test_apply_refund_rejects_unrefundable_status(self):
        self.order.status = OrderInfo.STATUS_FINISHED
        self.order.save()
        result = execute_tool('apply_refund', {'order_id': self.order.id}, self.session)
        self.assertFalse(result['ok'])
        self.assertIn('不支持申请退款', result['message'])
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, OrderInfo.STATUS_FINISHED)

    def test_apply_refund_duplicate_pending_rejected(self):
        execute_tool('apply_refund', {'order_id': self.order.id}, self.session)
        result = execute_tool('apply_refund', {'order_id': self.order.id}, self.session)
        self.assertFalse(result['ok'])
        self.assertIn('已有退款申请待审核', result['message'])
        self.assertEqual(self.order.refunds.count(), 1)

    def test_apply_refund_other_customers_order_rejected(self):
        other_info = UserInfo.objects.create(
            auth_user=User.objects.create_user(username='ai_ref_c2', password='pw123456'),
            nickname='别人', phone='13800000032',
        )
        other_session = ChatSession.objects.create(customer=other_info, status=10)
        result = execute_tool('apply_refund', {'order_id': self.order.id}, other_session)
        self.assertIn('没有找到订单', result.get('error', ''))
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, OrderInfo.STATUS_PAID)


class RecommendTest(TestCase):
    """历史推荐与一键复购：画像口径、推荐理由、下架/缺货过滤。"""

    def setUp(self):
        self.auth_user, self.customer = make_customer('ai_rec1', '常客', '13800000011')
        self.merchant = make_merchant('ai_shop1', '测试川菜馆')
        self.p_hot = ProductInfo.objects.create(
            merchant=self.merchant, name='招牌套餐', price=Decimal('30.00'), stock=10, status=10,
        )
        self.p_side = ProductInfo.objects.create(
            merchant=self.merchant, name='配菜', price=Decimal('10.00'), stock=10, status=10,
        )
        self.p_off = ProductInfo.objects.create(
            merchant=self.merchant, name='已下架菜', price=Decimal('20.00'), stock=10, status=20,
        )
        self._make_order([(self.p_hot, 1), (self.p_side, 2)])
        self._make_order([(self.p_hot, 1)])

    def _make_order(self, pairs, status=OrderInfo.STATUS_FINISHED):
        total = sum((p.price * q for p, q in pairs), Decimal('0'))
        order = OrderInfo.objects.create(
            order_no=uuid.uuid4().hex[:20], user=self.customer, merchant=self.merchant,
            address_snapshot='测试地址', total_amount=total, delivery_fee=Decimal('2.00'),
            pay_amount=total + Decimal('2.00'), status=status,
        )
        for p, q in pairs:
            OrderItem.objects.create(
                order=order, product=p, product_name=p.name,
                price=p.price, quantity=q, amount=p.price * q,
            )
        return order

    def test_profile_counts_orders_not_items(self):
        """商户维度按订单数统计：两笔订单即使含 3 条明细也只算 2 单。"""
        profile = build_profile(self.customer)
        self.assertEqual(profile['orderCount'], 2)
        self.assertEqual(profile['topMerchants'][0]['orders'], 2)
        # 招牌套餐出现在两笔订单中
        self.assertEqual(profile['topDishes'][0]['name'], '招牌套餐')
        self.assertEqual(profile['topDishes'][0]['times'], 2)

    def test_recommend_prefers_history_and_explains(self):
        dishes = recommend_dishes(self.customer, limit=6)
        self.assertTrue(dishes)
        self.assertEqual(dishes[0]['name'], '招牌套餐')
        self.assertIn('你点过', dishes[0]['reason'])

    def test_recommend_excludes_offline(self):
        names = [d['name'] for d in recommend_dishes(self.customer, limit=10)]
        self.assertNotIn('已下架菜', names)

    def test_recommend_cold_start(self):
        """无历史顾客也能拿到推荐（走全站热销兜底）。"""
        _, stranger = make_customer('ai_new1', '新客', '13800000012')
        dishes = recommend_dishes(stranger, limit=3)
        self.assertTrue(dishes)
        self.assertTrue(all(d['reason'] for d in dishes))

    def test_reorder_skips_offline(self):
        """最近订单含下架菜时，复购草稿应跳过并记录 skipped。"""
        self._make_order([(self.p_hot, 1), (self.p_off, 1)])
        order, items, missing = build_reorder(self.customer)
        self.assertIsNotNone(order)
        self.assertEqual([p.name for p, _ in items], ['招牌套餐'])
        self.assertTrue(any('已下架菜' in m for m in missing))

    def test_reorder_skips_out_of_stock(self):
        self.p_hot.stock = 0
        self.p_hot.save()
        _, items, missing = build_reorder(self.customer)
        self.assertNotIn('招牌套餐', [p.name for p, _ in items])
        self.assertTrue(any('库存不足' in m for m in missing))

    def test_reorder_without_history(self):
        _, stranger = make_customer('ai_new2', '新客二', '13800000013')
        order, items, missing = build_reorder(stranger)
        self.assertIsNone(order)
        self.assertEqual(items, [])

    def test_recommend_endpoint_scope(self):
        """推荐接口返回的是当前登录顾客的画像。"""
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {make_token(self.auth_user)}'
        res = self.client.get('/api/v1/ai/recommend')
        self.assertEqual(res.status_code, 200)
        data = res.json()['data']
        self.assertEqual(data['profile']['orderCount'], 2)
        self.assertTrue(data['dishes'])

    def test_reorder_endpoint_creates_draft(self):
        """复购取最近一笔订单：最近一单只有 1 个菜，草稿也应为 1 条明细。"""
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Bearer {make_token(self.auth_user)}'
        res = self.client.post('/api/v1/ai/reorder', data='{}', content_type='application/json')
        self.assertEqual(res.status_code, 200)
        payload = res.json()['data']
        self.assertTrue(payload['draftId'])
        draft = OrderDraft.objects.get(id=payload['draftId'])
        self.assertEqual(draft.customer, self.customer)
        self.assertEqual(draft.merchant, self.merchant)
        self.assertEqual(draft.items.count(), 1)
        self.assertEqual(draft.items.first().product.name, '招牌套餐')


class AiSessionAndMockEnhancementTest(TestCase):
    """验证草稿字段完整性、本轮草稿隔离、超 20 条消息上下文截取与离线 Mock 能力。"""

    def setUp(self):
        self.auth_user, self.customer = make_customer('ai_enh', '增强测试顾客', '13800000041')
        self.token = make_token(self.auth_user)
        self.merchant = make_merchant('ai_enh_shop', '川香小馆')
        self.p1 = ProductInfo.objects.create(
            merchant=self.merchant, name='招牌川菜套餐', price=Decimal('32.80'), stock=20, status=10,
        )
        self.p2 = ProductInfo.objects.create(
            merchant=self.merchant, name='水煮肉片', price=Decimal('28.00'), stock=20, status=10,
        )
        self.session = ChatSession.objects.create(customer=self.customer, status=10)

    def _chat(self, message):
        return self.client.post(
            '/api/v1/ai/chat',
            data=json.dumps({'sessionId': self.session.id, 'message': message}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.token}',
        ).json()

    def test_mock_matches_specific_dish_quantity_and_remark(self):
        with self.settings(LLM_API_KEY=''):
            body = self._chat('我想吃川香小馆的水煮肉片2份，不要香菜')
        self.assertEqual(body['code'], '00000')
        draft = body['data']['draft']
        self.assertIsNotNone(draft)
        self.assertEqual(draft['merchantName'], '川香小馆')
        self.assertEqual(draft['merchant'], '川香小馆')
        self.assertEqual(draft['remark'], '不要香菜')
        self.assertEqual(draft['items'][0]['name'], '水煮肉片')
        self.assertEqual(draft['items'][0]['quantity'], 2)

    def test_non_order_turn_does_not_reattach_old_pending_draft(self):
        with self.settings(LLM_API_KEY=''):
            first = self._chat('来一份川香小馆的水煮肉片')
            self.assertIsNotNone(first['data']['draft'])
            second = self._chat('你能做什么')
            self.assertIsNone(second['data']['draft'])

    def test_long_session_keeps_latest_messages(self):
        from .agent import _build_messages
        from .models import ChatMessage

        for i in range(12):
            ChatMessage.objects.create(session=self.session, role='user', content=f'旧问题{i}')
            ChatMessage.objects.create(session=self.session, role='assistant', content=f'旧回答{i}')
        ChatMessage.objects.create(session=self.session, role='user', content='最新第25条消息')
        msgs = _build_messages(self.session)
        self.assertEqual(msgs[-1]['content'], '最新第25条消息')
        self.assertEqual(len(msgs), 21)  # 1 system + 20 recent history


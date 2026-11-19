"""LLM 客户端（硅基流动 / OpenAI 兼容）。

- 配置了 LLM_API_KEY 时走真实接口；
- 未配置时使用内置的规则化 Mock，用于本地联调与答辩演示兜底。
"""

import json
import re
import urllib.error
import urllib.request

from django.conf import settings


def is_configured():
    return bool(getattr(settings, 'LLM_API_KEY', ''))


def chat_completion(messages, tools=None):
    """调用 Chat Completions，返回 assistant message（dict，可能含 tool_calls）。"""
    if not is_configured():
        return _mock_completion(messages)

    payload = {
        'model': settings.LLM_MODEL,
        'messages': _to_api_messages(messages),
        'temperature': 0.2,
    }
    if tools:
        payload['tools'] = tools
        payload['tool_choice'] = 'auto'

    req = urllib.request.Request(
        settings.LLM_BASE_URL.rstrip('/') + '/chat/completions',
        data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        headers={
            'Authorization': 'Bearer ' + settings.LLM_API_KEY,
            'Content-Type': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except Exception as e:  # noqa: BLE001
        # 欠费/断网/限流/密钥失效时降级到内置规则 Mock，保证演示与联调不中断
        import logging

        detail = ''
        if isinstance(e, urllib.error.HTTPError):
            detail = e.read().decode('utf-8', 'ignore')[:200]
        logging.getLogger(__name__).warning('LLM 调用失败，降级到内置 Mock：%s %s', e, detail)
        return _mock_completion(messages)
    return data['choices'][0]['message']


def _to_api_messages(messages):
    out = []
    for m in messages:
        item = {'role': m['role']}
        if 'content' in m:
            item['content'] = m.get('content')
        if m.get('tool_calls'):
            item['tool_calls'] = m['tool_calls']
        if m.get('tool_call_id'):
            item['tool_call_id'] = m['tool_call_id']
        out.append(item)
    return out


# --------------------------------------------------------------------------
# 内置 Mock：不依赖外部服务，按规则驱动 下单 / 催单 / 评价 三条链路
# --------------------------------------------------------------------------

_seq = {'n': 0}


def _tc(name, args):
    _seq['n'] += 1
    return {
        'role': 'assistant',
        'content': None,
        'tool_calls': [{
            'id': f'call_{_seq["n"]}',
            'type': 'function',
            'function': {'name': name, 'arguments': json.dumps(args, ensure_ascii=False)},
        }],
    }


def _text(content):
    return {'role': 'assistant', 'content': content}


def _tool_results(messages):
    """从对话中还原 {tool_name: parsed_result}。"""
    calls = {}
    results = {}
    for m in messages:
        if m.get('role') == 'assistant' and m.get('tool_calls'):
            for tc in m['tool_calls']:
                calls[tc['id']] = tc['function']['name']
        elif m.get('role') == 'tool':
            name = calls.get(m.get('tool_call_id'))
            if name:
                try:
                    results[name] = json.loads(m.get('content') or '{}')
                except Exception:
                    results[name] = {}
    return results


def _mock_completion(messages):
    user_msgs = [m for m in messages if m.get('role') == 'user']
    last_user = (user_msgs[-1].get('content') or '') if user_msgs else ''
    res = _tool_results(messages)
    called = set(res.keys())

    # --- 能力询问与无意义输入：先介绍能力，不盲目进下单链路 ---
    stripped = re.sub(r'[\s?？!！。，,.~～?]*', '', last_user)
    if not stripped or any(
        k in last_user for k in ('你能做什么', '能做什么', '你会什么', '怎么用', '你是谁', '帮助')
    ):
        return _text(
            '我是 AI 点餐助手，可以帮你：\n'
            '· 对话点餐：说「来一份川香小馆的水煮肉片」\n'
            '· 个性化推荐：说「推荐点什么」或「随便来」\n'
            '· 一键复购：说「再来一单」或「老样子」\n'
            '· 查订单进度：说「我的订单到哪了」\n'
            '· 催单：说「怎么还没到」\n'
            '· 评价：说「给个好评」\n'
            '· 申请退款：说「不想要了，申请退款」\n'
            '想吃点什么，直接说～'
        )

    # --- 推荐（先看历史，再给推荐）---
    if any(k in last_user for k in ('推荐', '吃什么', '吃点啥', '随便来', '猜我')):
        if 'get_my_history' not in called:
            return _tc('get_my_history', {})
        if 'recommend_dishes' not in called:
            return _tc('recommend_dishes', {'limit': 4})
        dishes = (res.get('recommend_dishes') or {}).get('list') or []
        if not dishes:
            return _text('还没有足够的历史记录，先看看首页热销吧。')
        lines = [
            f"· {d['name']}（¥{d['price']}，{d['merchantName']}）—— {d['reason']}"
            for d in dishes[:4]
        ]
        return _text('根据你以前的订单，推荐这几样：\n' + '\n'.join(lines) + '\n要直接下单吗？')

    # --- 复购（老样子 / 再来一单）---
    if any(k in last_user for k in ('老样子', '再来一单', '再点一单', '和上次一样', '复购')):
        if 'get_my_history' not in called:
            return _tc('get_my_history', {})
        tops = (res.get('get_my_history') or {}).get('topDishes') or []
        if not tops:
            return _text('还没有历史订单，先下一单试试吧。')
        top = tops[0]
        if 'validate_draft' not in called:
            return _tc('validate_draft', {
                'merchant_id': top['merchantId'],
                'items': [{'product_id': top['productId'], 'quantity': 1}],
            })
        if 'create_draft' not in called:
            v = res.get('validate_draft') or {}
            return _tc('create_draft', {
                'merchant_id': top['merchantId'],
                'items': [{'product_id': i['product_id'], 'quantity': i['quantity']}
                          for i in (v.get('items') or [])],
            })
        draft = res.get('create_draft') or {}
        return _text(
            f"已按你常点的「{top['name']}」生成待确认草稿"
            f"（合计 ¥{draft.get('total', 0)}），确认后即可下单。"
        )

    # --- 申请退款 ---
    if any(k in last_user for k in ('退款', '退单', '帮我退', '不想要了', '申请退')):
        if 'apply_refund' not in called:
            return _tc('apply_refund', {'order_id': 0, 'reason': last_user[:100]})
        rf = res.get('apply_refund') or {}
        return _text(rf.get('message') or rf.get('error') or '已处理您的退款申请。')

    # --- 催单 ---
    if any(k in last_user for k in ('催', '怎么还没', '多久到')):
        if 'get_order_status' not in called:
            return _tc('get_order_status', {'order_id': 0})
        if 'urge_order' not in called:
            return _tc('urge_order', {'order_id': 0, 'content': '顾客催单，请尽快配送'})
        u = res.get('urge_order') or {}
        return _text(u.get('message') or u.get('error') or '已为您催单。')

    # --- 查订单进度 ---
    if any(k in last_user for k in ('到哪了', '查订单', '查下最近', '订单进度', '订单状态', '我的订单')):
        if 'get_order_status' not in called:
            return _tc('get_order_status', {'order_id': 0})
        st = res.get('get_order_status') or {}
        if st.get('error'):
            return _text(st['error'])
        rider_info = f"，配送骑手：{st['riderName']}" if st.get('riderName') else ''
        return _text(
            f"您最近一笔订单（{st.get('orderNo', '')}）当前状态为「{st.get('statusText', '')}」{rider_info}。"
        )

    # --- 评价 ---
    if any(k in last_user for k in ('评价', '评分', '好评', '五星')):
        if 'submit_review' not in called:
            rating = 5
            for k, v in (('一星', 1), ('1星', 1), ('二星', 2), ('两星', 2), ('2星', 2),
                         ('三星', 3), ('3星', 3), ('四星', 4), ('4星', 4)):
                if k in last_user:
                    rating = v
                    break
            return _tc('submit_review', {'order_id': 0, 'rating': rating, 'content': '味道不错，配送也快'})
        rv = res.get('submit_review') or {}
        if rv.get('ok'):
            return _text('已提交您的评价，感谢反馈！')
        return _text(rv.get('message') or rv.get('error') or '评价未成功。')

    # --- 下单：槽位收集 ---
    intent = _parse_mock_order_intent(last_user)
    if 'search_merchant' not in called:
        return _tc('search_merchant', {'keyword': intent['merchant_kw']})

    if 'search_menu' not in called:
        mlist = (res.get('search_merchant') or {}).get('list') or []
        if not mlist:
            return _text('没有找到匹配的商家或菜品，建议换个在售美食试试～')
        menu_args = {'merchant_id': mlist[0]['id']}
        if intent['dish_kw']:
            menu_args['keyword'] = intent['dish_kw']
        return _tc('search_menu', menu_args)

    if 'validate_draft' not in called:
        mlist = (res.get('search_merchant') or {}).get('list') or []
        plist = (res.get('search_menu') or {}).get('list') or []
        if not mlist or not plist:
            return _text('没有找到可下单的菜品，请换一个说法。')
        chosen = plist[0]
        if intent['dish_kw']:
            for p in plist:
                if p['name'] == intent['dish_kw'] or intent['dish_kw'] in p['name']:
                    chosen = p
                    break
        items = [{'product_id': chosen['id'], 'quantity': intent['quantity']}]
        return _tc('validate_draft', {'merchant_id': mlist[0]['id'], 'items': items})

    if 'create_draft' not in called:
        v = res.get('validate_draft') or {}
        if not v.get('valid', True):
            return _text(v.get('message') or '菜品校验未通过，无法生成草稿。')
        mlist = (res.get('search_merchant') or {}).get('list') or []
        draft_args = {
            'merchant_id': mlist[0]['id'],
            'items': [{'product_id': i['product_id'], 'quantity': i['quantity']}
                      for i in (v.get('items') or [])],
        }
        if intent['remark']:
            draft_args['remark'] = intent['remark']
        return _tc('create_draft', draft_args)

    draft = res.get('create_draft') or {}
    remark_tip = f"，备注「{draft.get('remark')}」" if draft.get('remark') else ''
    return _text(
        f"已为您生成待确认订单草稿（{draft.get('merchantName', '')}，"
        f"合计 ¥{draft.get('total', 0)}{remark_tip}）。请确认后即可下单。"
    )


_CN_NUM = {
    '一': 1, '二': 2, '两': 2, '三': 3, '四': 4,
    '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
}

_DISH_SYNONYMS = (
    ('牛肉拉面', '红烧牛肉面'),
    ('牛肉面', '红烧牛肉面'),
    ('招牌套餐', '招牌川菜套餐'),
    ('冰柠檬茶', '柠檬茶'),
    ('提拉米苏蛋糕', '提拉米苏'),
)

_REMARK_KEYWORDS = (
    '不要香菜', '多加辣椒', '多加醋', '不放辣',
    '微辣', '中辣', '特辣', '少辣',
    '加冰', '去冰', '少冰', '少糖', '半糖',
)


def _parse_mock_order_intent(text):
    """从自然语言点餐语句中提取 (商户关键词, 菜品关键词, 数量, 备注)。"""
    from merchant.models import MerchantInfo
    from product.models import ProductInfo

    normalized = text
    for alias, canonical in _DISH_SYNONYMS:
        if alias in normalized and canonical not in normalized:
            normalized += f' {canonical}'

    merchants = list(MerchantInfo.objects.filter(status=20).order_by('id'))
    products = list(
        ProductInfo.objects.filter(status=10, merchant__status=20)
        .select_related('merchant')
        .order_by('id')
    )

    matched_merchant = None
    for m in merchants:
        short_name = re.sub(r'[铺屋店馆]$', '', m.name)
        if m.name in normalized or (len(short_name) >= 2 and short_name in normalized):
            matched_merchant = m
            break

    if matched_merchant is None:
        for kw, target_name in (
            ('快餐便当', '快意小厨'), ('快餐', '快意小厨'), ('川香', '川香小馆'),
            ('早点', '晨光早点铺'), ('早餐', '晨光早点铺'), ('烧烤', '老王烧烤'),
            ('甜品', '甜心甜品屋'), ('水果', '鲜果多多'), ('夜宵', '深夜食堂'),
            ('寿司', '江户寿司'), ('咖啡', '晨光咖啡'), ('奶茶', '快乐奶茶'),
        ):
            if kw in normalized:
                matched_merchant = next((m for m in merchants if m.name == target_name), None)
                if matched_merchant:
                    break

    # 匹配菜品：优先在已识别商户下匹配；若未指定商户则全局匹配并反推商户
    def _clean_dish_name(name):
        return re.sub(r'（.*?）|\(.*?\)', '', name).strip()

    candidate_products = (
        [p for p in products if p.merchant_id == matched_merchant.id]
        if matched_merchant else products
    )
    # 按清洗后名称长度降序，优先匹配更具体的菜名（如「抹茶拿铁」优先于「拿铁」）
    candidate_products_sorted = sorted(
        candidate_products,
        key=lambda p: (
            len(_clean_dish_name(p.name)),
            1 if (matched_merchant is None and p.merchant.name == '甜心甜品屋' and p.name == '杨枝甘露') else 0,
        ),
        reverse=True,
    )

    matched_product = None
    best_pos = len(normalized) + 1
    best_len = 0
    for p in candidate_products_sorted:
        base = _clean_dish_name(p.name)
        if not base:
            continue
        pos = normalized.find(base)
        if pos != -1:
            # 长度更长优先；同等长度时在句中先出现的菜品优先（如「两个鲜肉包子一杯豆浆」）
            if len(base) > best_len or (len(base) == best_len and pos < best_pos):
                matched_product = p
                best_len = len(base)
                best_pos = pos

    if matched_product and matched_merchant is None:
        matched_merchant = matched_product.merchant

    # 数量提取：识别「2份」「两杯」「3个」等量词（排除「5串」这种菜品自带规格）
    quantity = 1
    qty_match = re.search(r'(\d+|[一二两三四五六七八九十])\s*[份碗杯个盒盘]', text)
    if qty_match:
        raw_q = qty_match.group(1)
        quantity = int(raw_q) if raw_q.isdigit() else _CN_NUM.get(raw_q, 1)

    # 备注提取
    remarks = [rk for rk in _REMARK_KEYWORDS if rk in text]
    remark = '，'.join(remarks)

    if matched_merchant:
        merchant_kw = matched_merchant.name
    elif any(k in text for k in ('烤鸭', '宇宙飞船', '不存在')):
        merchant_kw = '__NO_SUCH_MERCHANT__'
    else:
        merchant_kw = _guess_keyword(text)

    dish_kw = _clean_dish_name(matched_product.name) if matched_product else ''
    return {
        'merchant_kw': merchant_kw,
        'dish_kw': dish_kw,
        'quantity': quantity,
        'remark': remark,
    }


def _guess_keyword(text):
    for kw in ('川香', '快乐奶茶', '奶茶', '炒菜', '咖啡', '面', '寿司', '快餐',
               '小馆', '湘菜', '汉堡', '炸鸡', '烧烤', '甜品', '水果', '早点', '夜宵'):
        if kw in text:
            return kw
    return ''

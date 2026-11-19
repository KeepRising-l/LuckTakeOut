<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showToast } from 'vant'
import { storage } from '@takeout/shared'
import { aiApi, money, orderApi } from '@/api'
import type { AiDraft } from '@/api'

/** AI 对话面板：首页半屏弹层与 /ai 页共用；closable 时带标题栏与关闭按钮 */
defineProps<{ closable?: boolean }>()
const emit = defineEmits<{ close: [] }>()

const router = useRouter()

interface Msg {
  role: 'user' | 'ai'
  text: string
  draft?: AiDraft
  confirmed?: boolean
  /** 用户气泡候补：与后续消息合并成一条一起发送 */
  pending?: boolean
}

const messages = ref<Msg[]>([
  { role: 'ai', text: '您好，我是 AI 点餐助手～可以直接告诉我想吃什么，比如「来一份川香小馆的招牌套餐」，我帮您下单。' },
])
/** 最近会话恢复：24h 内复用上次会话（误关面板/刷新不丢上下文），过期或失效自动新建 */
const SESSION_KEY = 'customerAiSession'
const SESSION_TTL_MS = 24 * 60 * 60 * 1000

/** 面板内只依赖 sessionId；恢复的旧会话仅有 id，其余字段用不到 */
type ActiveSession = { sessionId: string }

function loadStoredSession(): ActiveSession | undefined {
  const raw = storage.getJSON<{ id: string; ts: number }>(SESSION_KEY)
  if (raw && Date.now() - raw.ts < SESSION_TTL_MS) return { sessionId: raw.id }
  storage.remove(SESSION_KEY)
  return undefined
}

function touchStoredSession(id: string) {
  storage.setJSON(SESSION_KEY, { id, ts: Date.now() })
}

const input = ref('')
const sending = ref(false)
const thinkingSeconds = ref(0)
const session = ref<ActiveSession | undefined>(loadStoredSession())
const listRef = ref<HTMLElement>()

/** 待发送消息缓冲：短暂停顿后合并为一条发送，处理中发消息不阻塞 */
const outbox = ref<string[]>([])
let flushTimer: ReturnType<typeof setTimeout> | undefined
const MERGE_WAIT_MS = 1800

async function ensureSession(): Promise<ActiveSession> {
  if (session.value) return session.value
  const created = await aiApi.createSession()
  const s = { sessionId: created.sessionId }
  session.value = s
  touchStoredSession(s.sessionId)
  return s
}

function scrollBottom() {
  nextTick(() => {
    listRef.value?.scrollTo({ top: listRef.value.scrollHeight, behavior: 'smooth' })
  })
}

function send(text?: string) {
  const msg = (text ?? input.value).trim()
  if (!msg) return
  input.value = ''
  // 与上一条还没发出的候补气泡合并展示，之后作为一条消息发给模型
  const last = messages.value[messages.value.length - 1]
  if (outbox.value.length && last?.role === 'user' && last.pending) {
    last.text += `\n（补充：${msg}）`
  } else {
    messages.value.push({ role: 'user', text: msg, pending: true })
  }
  outbox.value.push(msg)
  scrollBottom()
  scheduleFlush()
}

function scheduleFlush() {
  if (flushTimer) clearTimeout(flushTimer)
  flushTimer = setTimeout(flushOutbox, MERGE_WAIT_MS)
}

async function flushOutbox() {
  flushTimer = undefined
  if (sending.value || !outbox.value.length) return
  const text = outbox.value.join('\n')
  outbox.value = []
  // 候补气泡转正
  for (const m of messages.value) {
    if (m.role === 'user' && m.pending) delete m.pending
  }

  sending.value = true
  thinkingSeconds.value = 0
  const timer = setInterval(() => { thinkingSeconds.value += 1 }, 1000)
  try {
    const s = await ensureSession()
    let replyData: { reply: string; draft?: AiDraft | null }
    try {
      replyData = await aiApi.chat(s.sessionId, text)
    } catch (e) {
      if (!(((e as Error).message || '').includes('会话不存在'))) throw e
      // 恢复的会话已失效（服务端无此会话）：清掉重建重试一次
      session.value = undefined
      storage.remove(SESSION_KEY)
      const fresh = await ensureSession()
      replyData = await aiApi.chat(fresh.sessionId, text)
    }
    touchStoredSession(s.sessionId)
    messages.value.push({ role: 'ai', text: replyData.reply, draft: replyData.draft ?? undefined })
  } catch (e) {
    messages.value.push({ role: 'ai', text: `出错了：${(e as Error).message}` })
  } finally {
    clearInterval(timer)
    sending.value = false
    scrollBottom()
    // 等待期间又攒了新消息（或正在合并窗口内），稍候继续
    if (outbox.value.length) scheduleFlush()
  }
}

async function confirmDraft(msg: Msg) {
  if (!msg.draft || msg.confirmed) return
  try {
    const r = await aiApi.confirmDraft(msg.draft.draftId)
    msg.confirmed = true
    // 确认即支付：不跳购物车/结算页，直接完成支付并进入订单详情
    try {
      await orderApi.pay(r.orderId)
      messages.value.push({
        role: 'ai',
        text: `已下单并支付成功！订单号 ${r.orderNo}，实付 ¥${money(r.actualAmount)}。正在为你跳转订单详情…`,
      })
      scrollBottom()
      setTimeout(() => router.push(`/orders/${r.orderId}`), 1200)
    } catch (payErr) {
      messages.value.push({
        role: 'ai',
        text: `订单已创建（${r.orderNo}，¥${money(r.actualAmount)}），但支付未完成：${(payErr as Error).message}。可到「订单」中继续支付。`,
      })
      scrollBottom()
    }
  } catch (e) {
    showToast((e as Error).message)
  }
}

onMounted(async () => {
  try {
    await ensureSession()
  } catch {
    /* 首次创建失败不阻塞，发送时会重试 */
  }
})
</script>

<template>
  <div class="ai-panel">
    <div v-if="closable" class="panel-head">
      <div class="ph-content">
        <span class="ph-title">AI 点餐助手</span>
        <span class="ph-tag">极速配餐</span>
      </div>
      <van-icon name="cross" class="ph-close" @click="emit('close')" />
    </div>

    <div ref="listRef" class="msg-list">
      <div v-for="(m, i) in messages" :key="i" class="msg-row" :class="m.role">
        <div class="avatar" :class="m.role">
          <van-icon :name="m.role === 'ai' ? 'service-o' : 'user-o'" />
        </div>
        <div class="bubble-wrap">
          <div class="bubble">{{ m.text }}</div>
          <div v-if="m.draft" class="draft-card">
            <div class="d-head">
              <div class="d-head-left">
                <van-icon name="shop-o" class="d-shop-icon" />
                <span class="d-shop-name">{{ m.draft.merchantName || m.draft.merchant }}</span>
              </div>
              <span class="d-head-badge">点餐草稿</span>
            </div>
            <div class="d-items-list">
              <div v-for="(it, k) in m.draft.items" :key="k" class="d-item">
                <span class="d-item-name">{{ it.name }} <em class="d-item-qty">×{{ it.quantity }}</em></span>
                <span v-if="it.price != null" class="d-item-price">¥{{ money(it.price * it.quantity) }}</span>
              </div>
            </div>
            <div class="d-addr" v-if="m.draft.address">
              <van-icon name="location-o" class="d-addr-icon" />
              <span class="d-addr-text">送至：{{ m.draft.address }}</span>
            </div>
            <div class="d-addr" v-if="m.draft.remark">
              <van-icon name="notes-o" class="d-addr-icon" />
              <span class="d-addr-text">备注：{{ m.draft.remark }}</span>
            </div>
            <div class="d-foot">
              <div class="d-total-wrap">
                <span class="d-total-label">合计</span>
                <span class="d-total-val"><small>¥</small>{{ money(m.draft.total) }}</span>
              </div>
              <van-button
                size="small"
                type="primary"
                round
                class="d-confirm-btn"
                :disabled="m.confirmed"
                @click="confirmDraft(m)"
              >
                {{ m.confirmed ? '已支付下单' : '确认并支付' }}
              </van-button>
            </div>
          </div>
        </div>
      </div>
      <div v-if="sending" class="msg-row ai">
        <div class="avatar ai"><van-icon name="service-o" /></div>
        <div class="bubble-wrap">
          <div class="bubble typing">
            <span class="typing-dot"></span>
            <span>AI 正在帮您智能配餐… {{ thinkingSeconds > 2 ? `${thinkingSeconds}s` : '' }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="input-bar">
      <van-field
        v-model="input"
        placeholder="想吃什么？直接告诉我（如：来份黄焖鸡小份微辣）"
        @keyup.enter="send()"
      />
      <van-button
        type="primary"
        round
        class="send-btn"
        :disabled="!input.trim()"
        @click="send()"
      >
        发送
      </van-button>
    </div>
  </div>
</template>

<style scoped>
.ai-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--canvas);
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  padding: 14px 16px 12px;
  border-bottom: 1px solid var(--hairline);
  background: var(--surface);
  border-radius: 16px 16px 0 0;
}

.ph-content {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ph-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-1);
}

.ph-tag {
  font-size: 10px;
  font-weight: 600;
  color: var(--brand-600);
  background: var(--brand-50);
  padding: 1px 6px;
  border-radius: 4px;
}

.ph-close {
  position: absolute;
  right: 14px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 18px;
  color: var(--ink-3);
  padding: 6px;
  cursor: pointer;
}

.msg-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px var(--gutter);
}

.msg-row {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.msg-row.user {
  flex-direction: row-reverse;
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 19px;
}

.avatar.ai {
  background: #fff5eb;
  color: var(--brand-500);
  border: 1px solid #ffe4cc;
}

.avatar.user {
  background: #e2e8f0;
  color: #334155;
}

.bubble-wrap {
  max-width: 78%;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bubble {
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-radius: 4px 14px 14px 14px;
  padding: 10px 14px;
  font-size: 14px;
  line-height: 1.55;
  color: var(--ink-1);
  word-break: break-all;
  white-space: pre-wrap;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}

.msg-row.user .bubble {
  background: var(--brand-500);
  border: none;
  color: #fffaf5;
  border-radius: 14px 4px 14px 14px;
  box-shadow: 0 3px 10px rgba(217, 83, 47, 0.22);
}

.typing {
  color: var(--ink-3);
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.typing-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--brand-500);
  display: inline-block;
  animation: pulse 1s infinite alternate;
}

@keyframes pulse {
  0% { opacity: 0.3; transform: scale(0.8); }
  100% { opacity: 1; transform: scale(1.2); }
}

/* 点餐草稿卡片：暖杏食集小票/收据风 */
.draft-card {
  background: #fffdf9;
  border-radius: 14px;
  padding: 14px 14px 12px;
  border: 1.5px dashed #d6c7b4;
  box-shadow: 0 6px 18px rgba(68, 48, 30, 0.08);
}

.d-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 9px;
  border-bottom: 1px dashed #e5d9ca;
}

.d-head-left {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
  font-size: 14px;
  color: var(--ink-1);
}

.d-shop-icon {
  color: var(--brand-500);
  font-size: 16px;
}

.d-head-badge {
  font-size: 10px;
  font-weight: 600;
  color: var(--brand-600);
  background: var(--brand-50);
  padding: 1px 6px;
  border-radius: 4px;
}

.d-items-list {
  padding: 6px 0;
}

.d-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  padding: 4px 0;
}

.d-item-name {
  color: var(--ink-2);
}

.d-item-qty {
  font-style: normal;
  color: var(--ink-3);
  font-size: 12px;
}

.d-item-price {
  color: var(--ink-1);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.d-addr {
  font-size: 12px;
  color: var(--ink-3);
  padding: 7px 0;
  border-top: 1px dashed #e5d9ca;
  display: flex;
  align-items: center;
  gap: 4px;
}

.d-foot {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
  padding-top: 6px;
}

.d-total-wrap {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.d-total-label {
  font-size: 12px;
  color: var(--ink-3);
}

.d-total-val {
  color: var(--brand-500);
  font-size: 18px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.d-total-val small {
  font-size: 12px;
  font-weight: 600;
  margin-right: 1px;
}

.d-confirm-btn {
  background: var(--ink-1) !important;
  border-color: var(--ink-1) !important;
  color: #fffaf5 !important;
  font-weight: 700;
  padding: 0 16px;
  box-shadow: 0 3px 10px rgba(35, 31, 29, 0.2);
}

.input-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px var(--gutter) calc(10px + env(safe-area-inset-bottom));
  background: var(--surface);
  border-top: 1px solid var(--hairline);
}

.input-bar :deep(.van-field) {
  background: #f8fafc;
  border-radius: var(--radius-pill);
  padding: 8px 14px;
  border: 1px solid #e2e8f0;
}

.input-bar :deep(.van-cell) {
  padding: 0 14px;
}

.send-btn {
  padding: 0 16px;
  font-weight: 700;
  flex-shrink: 0;
}
</style>

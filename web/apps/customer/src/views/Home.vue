<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showConfirmDialog, showSuccessToast, showToast } from 'vant'
import TabBar from '@/components/TabBar.vue'
import AiChatPanel from '@/components/AiChatPanel.vue'
import { aiApi, merchantApi, money, orderApi, pickImage } from '@/api'
import type { RecommendedDish, TasteProfile } from '@/api'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const keyword = ref('')
const loading = ref(false)
const merchants = ref<Awaited<ReturnType<typeof merchantApi.nearby>>>([])

/** AI 半屏对话面板：从底部展开，停留在本页 */
const showAi = ref(false)

/** 猜你想吃：口味画像 + 推荐菜品（无历史时后端返回冷启动结果） */
const taste = ref<{ profile: TasteProfile; dishes: RecommendedDish[] } | null>(null)
const reordering = ref(false)

/** 分类入口：高清实拍美食缩略图（暖杏食集风） */
const cats = [
  { name: '炒菜', img: '/media/products/sichuan/shuizhu_pork.jpg', kw: '炒菜' },
  { name: '奶茶', img: '/media/products/milktea/bubble_tea.jpg', kw: '奶茶' },
  { name: '快餐', img: '/media/products/fastfood/chicken_burger.jpg', kw: '快餐' },
  { name: '烧烤', img: '/media/products/bbq/lamb_skewers.jpg', kw: '烧烤' },
  { name: '水果', img: '/media/products/fruit/fruit_bowl.jpg', kw: '水果' },
  { name: '甜品', img: '/media/products/dessert/yangzhi_ganlu.jpg', kw: '甜品' },
  { name: '早餐', img: '/media/products/breakfast/steamed_bun.jpg', kw: '早餐' },
  { name: '夜宵', img: '/media/products/supper/crayfish.jpg', kw: '夜宵' },
] as const

async function load() {
  loading.value = true
  try {
    merchants.value = await merchantApi.nearby({ page: 1, size: 20 })
  } catch {
    merchants.value = []
  } finally {
    loading.value = false
  }
}

function onSearch() {
  router.push({ path: '/search', query: keyword.value ? { keyword: keyword.value } : {} })
}

async function loadTaste() {
  try {
    taste.value = await aiApi.recommend()
  } catch {
    taste.value = null
  }
}

/** 再点一单：按最近订单生成草稿 → 确认 → 直接支付，不经过购物车与结算页 */
async function onReorder() {
  if (reordering.value) return
  reordering.value = true
  try {
    const d = await aiApi.reorder()
    const summary = d.items.map((i) => `${i.name} ×${i.quantity}`).join('、')
    const confirmed = await showConfirmDialog({
      title: '再点一单',
      message: `${d.merchantName}：${summary}，合计 ¥${money(d.total)}`,
      confirmButtonText: '确认并支付',
      cancelButtonText: '再看看',
    }).then(() => true).catch(() => false)
    if (!confirmed) return

    const r = await aiApi.confirmDraft(d.draftId)
    await orderApi.pay(r.orderId)
    showSuccessToast('支付成功')
    router.push(`/orders/${r.orderId}`)
  } catch (e) {
    showToast((e as Error).message)
  } finally {
    reordering.value = false
  }
}

onMounted(() => {
  if (!auth.isLogin) router.replace('/login')
  else {
    load()
    loadTaste()
  }
})
</script>

<template>
  <div class="home-page">
    <!-- 顶部 Hero 区域：暖杏食集通透浅色顶栏 -->
    <header class="home-header">
      <div class="brand-row">
        <div class="brand-badge">
          <span class="brand-name">LuckTakeOut</span>
          <span class="brand-dot">·</span>
          <span class="brand-sub-mark">食集</span>
        </div>
        <div class="addr-bar" @click="router.push('/addresses')">
          <van-icon name="location-o" class="addr-icon" />
          <span class="addr-text">{{ auth.user?.nickname ? `${auth.user.nickname} 的地址` : '选择送餐地址' }}</span>
          <van-icon name="arrow-down" class="addr-arrow" />
        </div>
      </div>

      <!-- 搜索与自然语言 AI 点餐一体化输入栏 -->
      <div class="smart-search-bar">
        <div class="search-input-area" @click="onSearch">
          <van-icon name="search" class="search-icon" />
          <span class="search-placeholder">{{ keyword || '想吃点什么？搜商家或招牌菜...' }}</span>
        </div>
        <button class="ai-trigger-btn" type="button" @click.stop="showAi = true">
          <span class="ai-sparkle">✦</span>
          <span>AI 选餐</span>
        </button>
      </div>
    </header>

    <!-- 分类导航：真实美食摄影缩略图 -->
    <div class="cat-grid">
      <div
        v-for="(c, i) in cats"
        :key="c.name"
        class="cat-item tk-rise"
        :style="{ '--i': i }"
        @click="router.push({ path: '/search', query: c.kw ? { keyword: c.kw } : {} })"
      >
        <div class="cat-thumb-wrap">
          <van-image class="cat-thumb" fit="cover" :src="c.img">
            <template #loading><van-icon name="photo-o" /></template>
          </van-image>
        </div>
        <span class="cat-name">{{ c.name }}</span>
      </div>
    </div>

    <!-- 猜你想吃 / 智能推荐区块 -->
    <section v-if="taste && taste.dishes.length" class="rec-block tk-rise">
      <div class="rec-head">
        <div class="rec-head-text">
          <div class="rec-title-wrap">
            <span class="rec-title">猜你想吃</span>
            <span class="rec-badge">智能推荐</span>
          </div>
          <span v-if="taste.profile.orderCount" class="rec-sub">
            常点「{{ taste.profile.topMerchants[0]?.name }}」· 客单均价 ¥{{ money(taste.profile.avgAmount) }}
          </span>
          <span v-else class="rec-sub">根据当季热门为您挑选心仪美食</span>
        </div>
        <van-button
          v-if="taste.profile.orderCount"
          class="rec-reorder-btn"
          size="small"
          round
          type="primary"
          :loading="reordering"
          @click="onReorder"
        >
          再来一单
        </van-button>
      </div>
      <div class="rec-scroll">
        <div
          v-for="d in taste.dishes"
          :key="d.productId"
          class="rec-card"
          @click="router.push(`/shop/${d.merchantId}`)"
        >
          <div class="rec-img-wrap">
            <van-image class="rec-img" radius="8" fit="cover" :src="d.image">
              <template #loading><van-icon name="photo-o" /></template>
            </van-image>
            <span class="rec-tag">推荐</span>
          </div>
          <div class="rec-name">{{ d.name }}</div>
          <div class="rec-price">
            <span class="yen">¥</span>{{ money(d.price) }}
          </div>
          <div class="rec-reason">{{ d.reason }}</div>
        </div>
      </div>
    </section>

    <!-- 附近商户列表 -->
    <div class="section-head">
      <span class="section-title">附近商家</span>
      <span class="section-count">精选好味</span>
    </div>

    <van-list v-model:loading="loading" :finished="true" finished-text="全部商家已加载完毕">
      <div
        v-for="(m, i) in merchants"
        :key="m.id"
        class="merchant-card tk-rise"
        :style="{ '--i': i }"
        @click="router.push(`/shop/${m.id}`)"
      >
        <van-image class="m-img" radius="10" fit="cover" :src="pickImage(m)">
          <template #loading><van-icon name="shop-o" /></template>
        </van-image>
        <div class="m-info">
          <div class="m-name-row">
            <div class="m-name">{{ m.name }}</div>
            <span v-if="m.isOpen === false" class="m-closed-tag">休息中</span>
          </div>
          <div class="m-rate-row">
            <div class="m-rating">
              <span class="star-icon">★</span>
              <span class="rating-val">{{ m.rating != null ? `${Number(m.rating).toFixed(1)} 分` : '暂无评分' }}</span>
            </div>
            <span v-if="m.openTime && m.closeTime" class="m-time">营业 {{ m.openTime }}-{{ m.closeTime }}</span>
          </div>
          <div class="m-desc">{{ m.description || '品质档口 · 新鲜现做' }}</div>
          <div class="m-meta">
            <span class="m-fee">配送 ¥{{ m.deliveryFee }}</span>
            <span class="m-badge" :class="{ closed: m.isOpen === false }">
              {{ m.isOpen === false ? '暂停接单' : '品质商家' }}
            </span>
          </div>
        </div>
      </div>
      <van-empty v-if="!loading && !merchants.length" description="附近暂无商家">
        <van-button round size="small" type="primary" @click="load">刷新看看</van-button>
      </van-empty>
    </van-list>

    <!-- AI 悬浮入口：与顶部搜索栏「✦ AI点餐」双入口并存，点击从底部展开半屏对话面板 -->
    <div v-if="!showAi" class="ai-fab" @click="showAi = true">
      <van-icon name="chat-o" />
      <span>AI</span>
    </div>
    <van-popup v-model:show="showAi" position="bottom" round :style="{ height: '62vh' }">
      <AiChatPanel closable @close="showAi = false" />
    </van-popup>

    <TabBar />
  </div>
</template>

<style scoped>
.home-page {
  min-height: 100vh;
  padding-bottom: 76px;
  background: var(--canvas);
}

/* ---------- 顶部 Hero（暖杏食集通透浅色风） ---------- */
.home-header {
  background: var(--canvas);
  padding: calc(env(safe-area-inset-top) + 14px) var(--gutter) 12px;
  color: var(--ink-1);
}

.brand-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.brand-badge {
  display: flex;
  align-items: baseline;
  gap: 4px;
  flex-shrink: 0;
}

.brand-name {
  font-family: var(--font-serif);
  font-size: 21px;
  font-weight: 700;
  letter-spacing: -0.3px;
  color: var(--ink-1);
}

.brand-dot {
  color: var(--brand-500);
  font-weight: 700;
}

.brand-sub-mark {
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 700;
  color: var(--brand-500);
}

.addr-bar {
  max-width: 175px;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  padding: 5px 10px;
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--ink-2);
  cursor: pointer;
  border: 1px solid var(--hairline-strong);
  box-shadow: var(--shadow-1);
}

.addr-icon {
  font-size: 13px;
  color: var(--brand-500);
}

.addr-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.addr-arrow {
  font-size: 10px;
  color: var(--ink-4);
}

/* 智能搜索与自然语言 AI 入口合一 */
.smart-search-bar {
  background: var(--surface);
  border-radius: 14px;
  height: 44px;
  display: flex;
  align-items: center;
  padding: 4px 4px 4px 14px;
  box-shadow: var(--shadow-1);
  border: 1px solid var(--hairline-strong);
}

.search-input-area {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--ink-3);
  font-size: 13px;
  cursor: pointer;
  min-width: 0;
}

.search-icon {
  font-size: 16px;
  color: var(--ink-4);
}

.search-placeholder {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ai-trigger-btn {
  display: flex;
  align-items: center;
  gap: 4px;
  background: var(--brand-500);
  color: #fffaf5;
  border: none;
  border-radius: 10px;
  padding: 7px 14px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 3px 10px rgba(217, 83, 47, 0.24);
  transition: transform 0.12s ease, background-color 0.15s ease;
  flex-shrink: 0;
}

.ai-trigger-btn:active {
  transform: scale(0.95);
  background: var(--brand-600);
}

.ai-sparkle {
  font-size: 12px;
  color: #ffe8d6;
}

/* ---------- 分类入口（高清实拍美食缩略图） ---------- */
.cat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px 8px;
  background: var(--surface);
  margin: 4px var(--gutter) 0;
  border-radius: 18px;
  padding: 16px 10px 14px;
  position: relative;
  border: 1px solid var(--hairline);
  box-shadow: var(--shadow-1);
}

.cat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  cursor: pointer;
}

.cat-thumb-wrap {
  width: 50px;
  height: 50px;
  border-radius: 14px;
  overflow: hidden;
  background: var(--surface-2);
  border: 1.5px solid #f0e6d9;
  box-shadow: 0 4px 10px rgba(68, 48, 30, 0.09);
  transition: transform 0.16s var(--ease-spring), box-shadow 0.16s ease;
}

.cat-thumb {
  width: 100%;
  height: 100%;
}

.cat-item:active .cat-thumb-wrap {
  transform: scale(0.92);
  box-shadow: 0 2px 5px rgba(68, 48, 30, 0.06);
}

.cat-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-2);
}

/* ---------- 猜你想吃 ---------- */
.rec-block {
  margin: 14px var(--gutter) 0;
  background: var(--surface);
  border: 1px solid var(--hairline);
  border-radius: 16px;
  padding: 14px 14px 12px;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.03);
}

.rec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.rec-head-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.rec-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

.rec-title {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  color: var(--ink-1);
}

.rec-badge {
  font-size: 10px;
  font-weight: 600;
  color: var(--brand-600);
  background: var(--brand-50);
  padding: 1px 6px;
  border-radius: 4px;
}

.rec-sub {
  font-size: 11px;
  color: var(--ink-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rec-reorder-btn {
  flex-shrink: 0;
  font-weight: 600;
  font-size: 12px;
  height: 28px;
  padding: 0 12px;
}

.rec-scroll {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding-bottom: 2px;
  -webkit-overflow-scrolling: touch;
}

.rec-scroll::-webkit-scrollbar {
  display: none;
}

.rec-card {
  flex: 0 0 102px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  cursor: pointer;
}

.rec-img-wrap {
  position: relative;
  width: 102px;
  height: 76px;
  border-radius: 8px;
  overflow: hidden;
  background: #f1f5f9;
}

.rec-img {
  width: 100%;
  height: 100%;
}

.rec-tag {
  position: absolute;
  top: 4px;
  left: 4px;
  background: rgba(15, 23, 42, 0.65);
  color: #fff;
  font-size: 9px;
  padding: 1px 4px;
  border-radius: 3px;
  backdrop-filter: blur(2px);
}

.rec-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-1);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rec-price {
  font-size: 14px;
  font-weight: 800;
  color: var(--brand-500);
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.rec-price .yen {
  font-size: 11px;
  font-weight: 600;
  margin-right: 1px;
}

.rec-reason {
  font-size: 11px;
  color: var(--ink-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ---------- 商家列表 ---------- */
.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 18px var(--gutter) 10px;
}

.section-title {
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-1);
}

.section-count {
  font-size: 12px;
  color: var(--ink-3);
}

.merchant-card {
  display: flex;
  gap: 12px;
  background: var(--surface);
  margin: 0 var(--gutter) 10px;
  border-radius: 14px;
  padding: 12px;
  border: 1px solid var(--hairline);
  box-shadow: 0 2px 10px rgba(15, 23, 42, 0.03);
  transition: transform 0.12s var(--ease-spring), box-shadow 0.12s ease;
  cursor: pointer;
}

.merchant-card:active {
  transform: scale(0.985);
  box-shadow: none;
}

.m-img {
  width: 86px;
  height: 86px;
  flex-shrink: 0;
  border-radius: 10px;
  background: #f1f5f9;
  border: 1px solid rgba(0, 0, 0, 0.04);
}

.m-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.m-name-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.m-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink-1);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.m-closed-tag {
  flex-shrink: 0;
  font-size: 10px;
  font-weight: 600;
  color: #64748b;
  background: #e2e8f0;
  padding: 1px 6px;
  border-radius: 4px;
}

.m-rate-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--ink-3);
  margin-top: 2px;
}

.m-rating {
  display: flex;
  align-items: center;
  gap: 2px;
  color: #ea580c;
  font-weight: 700;
}

.star-icon {
  font-size: 13px;
  color: #f59e0b;
}

.rating-val {
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.m-sold,
.m-time {
  font-size: 11px;
}

.m-desc {
  font-size: 12px;
  color: var(--ink-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-top: 2px;
}

.m-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

.m-fee {
  font-size: 10px;
  color: var(--ink-3);
  background: #f1f5f9;
  border-radius: 4px;
  padding: 1px 5px;
}

.m-badge {
  font-size: 10px;
  color: var(--brand-700);
  background: var(--brand-50);
  border-radius: 4px;
  padding: 1px 5px;
  font-weight: 600;
}

.m-badge.closed {
  color: #64748b;
  background: #f1f5f9;
}

/* ---------- AI 悬浮入口（暖杏食集赤陶风） ---------- */
.ai-fab {
  position: fixed;
  right: 16px;
  bottom: calc(76px + env(safe-area-inset-bottom));
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: linear-gradient(145deg, #e06441 0%, #d9532f 70%, #c04523 100%);
  color: #fffaf5;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.5px;
  box-shadow: 0 6px 18px rgba(217, 83, 47, 0.34);
  z-index: 10;
  cursor: pointer;
  transition: transform 0.15s var(--ease-spring);
}

.ai-fab:active {
  transform: scale(0.88);
}

.ai-fab .van-icon {
  font-size: 20px;
}
</style>

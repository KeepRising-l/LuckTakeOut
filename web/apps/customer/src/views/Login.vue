<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showSuccessToast, showToast } from 'vant'
import { authApi } from '@/api'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const phone = ref('')
const code = ref('')
const loading = ref(false)
const counting = ref(false)
const countdown = ref(0)
let timer: number | undefined

async function sendCode() {
  if (!/^1[3-9]\d{9}$/.test(phone.value)) return showToast('请输入正确的手机号')
  try {
    const res = await authApi.sendCode(phone.value)
    if (res?.code) code.value = res.code
    showSuccessToast(`验证码已发送：${res?.code || '123456'}`)
    counting.value = true
    countdown.value = 60
    timer = window.setInterval(() => {
      countdown.value--
      if (countdown.value <= 0) {
        clearInterval(timer)
        counting.value = false
      }
    }, 1000)
  } catch (e) {
    showToast((e as Error).message)
  }
}

async function doLogin() {
  if (!/^1[3-9]\d{9}$/.test(phone.value)) return showToast('请输入正确的手机号')
  if (!code.value) return showToast('请输入验证码')
  loading.value = true
  try {
    const res = await authApi.login(phone.value, code.value)
    auth.setLogin(res.accessToken, res.user)
    showSuccessToast('登录成功')
    const redirect = router.currentRoute.value.query.redirect
    router.replace(typeof redirect === 'string' && redirect.startsWith('/') ? redirect : '/')
  } catch (e) {
    showToast((e as Error).message)
  } finally {
    loading.value = false
  }
}

function fillTest() {
  phone.value = '13700000001'
  code.value = '123456'
}

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <div class="login-page">
    <!-- 顶部美食画报头图 + 暖米白渐隐 -->
    <div class="hero-banner">
      <img class="hero-img" :src="'/media/products/sichuan/shuizhu_pork.jpg'" alt="LuckTakeOut" />
      <div class="hero-mask"></div>
      <div class="hero-text">
        <span class="hero-tag">WARM BISTRO · AI ORDERING</span>
        <h1 class="brand-title">LuckTakeOut <em>· 食集</em></h1>
        <p class="brand-subtitle">好好吃饭，AI 帮你挑好味</p>
      </div>
    </div>

    <!-- 登录表单卡片 -->
    <div class="login-body">
      <div class="login-card">
        <div class="card-head">
          <h2>欢迎回来</h2>
          <span>手机号快捷登录，未注册将自动建档</span>
        </div>

        <div class="field-group">
          <div class="field-box">
            <van-field
              id="phone"
              v-model="phone"
              type="tel"
              maxlength="11"
              placeholder="请输入 11 位手机号"
              clearable
            >
              <template #left-icon><van-icon name="phone-o" class="f-icon" /></template>
            </van-field>
          </div>
          <div class="field-box">
            <van-field
              id="code"
              v-model="code"
              type="digit"
              maxlength="6"
              placeholder="请输入验证码"
              @keyup.enter="doLogin"
            >
              <template #left-icon><van-icon name="shield-o" class="f-icon" /></template>
              <template #button>
                <button
                  type="button"
                  class="code-btn"
                  :disabled="counting"
                  @click="sendCode"
                >
                  {{ counting ? `${countdown}s` : '获取验证码' }}
                </button>
              </template>
            </van-field>
          </div>
        </div>

        <van-button
          type="primary"
          block
          round
          size="large"
          class="login-btn"
          :loading="loading"
          @click="doLogin"
        >
          进入食集
        </van-button>

        <button type="button" class="test-btn" @click="fillTest">
          一键填入演示账号（13700000001 / 123456）
        </button>
      </div>

      <p class="login-foot">演示账号内置历史订单，可直接体验「猜你想吃」与 AI 对话下单</p>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  background: var(--canvas);
  display: flex;
  flex-direction: column;
}

/* ---------- 顶部美食画报头图 ---------- */
.hero-banner {
  position: relative;
  height: 248px;
  overflow: hidden;
  background: #2b2523;
}

.hero-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  filter: brightness(0.76) saturate(1.05);
  transform: scale(1.02);
}

.hero-mask {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    180deg,
    rgba(35, 31, 29, 0.25) 0%,
    rgba(35, 31, 29, 0.45) 55%,
    var(--canvas) 100%
  );
}

.hero-text {
  position: absolute;
  left: 22px;
  right: 22px;
  bottom: 26px;
  color: #fffaf5;
}

.hero-tag {
  display: inline-block;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 1.4px;
  color: #f6d5cb;
  background: rgba(35, 31, 29, 0.55);
  backdrop-filter: blur(6px);
  padding: 3px 9px;
  border-radius: var(--radius-pill);
  margin-bottom: 8px;
}

.brand-title {
  font-family: var(--font-serif);
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.3px;
  color: var(--ink-1);
  text-shadow: 0 1px 12px rgba(248, 245, 240, 0.9);
}

.brand-title em {
  font-style: normal;
  color: var(--brand-500);
}

.brand-subtitle {
  margin-top: 4px;
  font-size: 13px;
  color: var(--ink-2);
  font-weight: 500;
}

/* ---------- 表单卡片 ---------- */
.login-body {
  padding: 0 18px 32px;
  flex: 1;
}

.login-card {
  background: var(--surface);
  border-radius: 20px;
  padding: 24px 18px 20px;
  border: 1px solid var(--hairline);
  box-shadow: var(--shadow-2);
}

.card-head {
  margin-bottom: 18px;
}

.card-head h2 {
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 700;
  color: var(--ink-1);
}

.card-head span {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  color: var(--ink-3);
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.field-box {
  background: var(--canvas);
  border: 1px solid var(--hairline-strong);
  border-radius: 12px;
  overflow: hidden;
  transition: border-color 0.15s ease;
}

.field-box:focus-within {
  border-color: var(--brand-500);
  background: var(--surface);
}

.field-box :deep(.van-field) {
  background: transparent;
  padding: 12px 14px;
}

.field-box :deep(.van-cell::after) {
  display: none;
}

.f-icon {
  font-size: 17px;
  color: var(--ink-3);
  margin-right: 6px;
}

.code-btn {
  border: none;
  background: var(--brand-50);
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 700;
  padding: 5px 12px;
  border-radius: var(--radius-pill);
  cursor: pointer;
}

.code-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.login-btn {
  margin-top: 20px;
  height: 46px;
  background: var(--brand-500) !important;
  border-color: var(--brand-500) !important;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 1px;
  box-shadow: var(--shadow-brand);
}

.test-btn {
  width: 100%;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--radius-pill);
  border: 1px dashed var(--hairline-strong);
  background: #fffdf9;
  color: var(--ink-2);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease;
}

.test-btn:active {
  border-color: var(--brand-500);
  color: var(--brand-600);
}

.login-foot {
  margin-top: 18px;
  text-align: center;
  font-size: 11.5px;
  color: var(--ink-3);
  line-height: 1.6;
}
</style>

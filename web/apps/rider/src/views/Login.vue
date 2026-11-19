<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { showToast, showSuccessToast } from 'vant'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const username = ref('')
const password = ref('')
const submitting = ref(false)

function fillTest() {
  username.value = 'rider1'
  password.value = 'rider123'
}

async function submit() {
  if (!username.value.trim() || !password.value) {
    showToast('请输入账号和密码')
    return
  }
  if (submitting.value) return
  submitting.value = true
  try {
    await auth.login(username.value.trim(), password.value)
    showSuccessToast('登录成功')
    router.replace('/')
  } catch (e) {
    showToast((e as Error).message || '登录失败')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-hero">
      <span class="hero-badge">LUCKTAKEOUT · 骑手端</span>
      <h1 class="brand-title">食集配送工作台</h1>
      <p>实时抢单 · 准时送达每一份美味</p>
    </div>

    <div class="login-card">
      <div class="card-title">骑手账号登录</div>
      <div class="field-group">
        <div class="field-box">
          <van-field
            v-model="username"
            name="username"
            left-icon="user-o"
            placeholder="请输入骑手账号"
            clearable
            @keyup.enter="submit"
          />
        </div>
        <div class="field-box">
          <van-field
            v-model="password"
            name="password"
            left-icon="lock"
            type="password"
            placeholder="请输入密码"
            @keyup.enter="submit"
          />
        </div>
      </div>

      <div class="login-actions">
        <van-button round block type="primary" size="large" class="login-btn" :loading="submitting" @click="submit">
          上线接单
        </van-button>
        <button type="button" class="test-btn" @click="fillTest">
          一键填充演示账号（rider1 / rider123）
        </button>
      </div>
    </div>

    <p class="login-tip">演示骑手：rider1 / rider123（骑手小李）</p>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  background: var(--canvas);
  padding: calc(env(safe-area-inset-top) + 44px) 18px 32px;
}

.login-hero {
  background: linear-gradient(155deg, #322a27 0%, #231f1d 100%);
  color: #fffaf5;
  border-radius: 20px;
  padding: 28px 22px;
  margin-bottom: 18px;
  box-shadow: var(--shadow-2);
}

.hero-badge {
  display: inline-block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 1.3px;
  color: #f3b09c;
  background: rgba(217, 83, 47, 0.2);
  padding: 3px 10px;
  border-radius: var(--radius-pill);
  margin-bottom: 12px;
}

.brand-title {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  color: #fffaf5;
}

.login-hero p {
  margin-top: 6px;
  font-size: 13px;
  color: #c7bdb5;
}

.login-card {
  background: var(--surface);
  border-radius: 20px;
  padding: 24px 18px 22px;
  border: 1px solid var(--hairline);
  box-shadow: var(--shadow-1);
}

.card-title {
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-1);
  margin-bottom: 16px;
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

.login-actions {
  margin-top: 20px;
}

.login-btn {
  height: 46px;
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
}

.login-tip {
  margin-top: 18px;
  text-align: center;
  font-size: 12px;
  color: var(--ink-3);
}
</style>

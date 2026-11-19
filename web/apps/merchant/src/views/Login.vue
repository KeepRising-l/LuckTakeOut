<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { login } from '@/api'
import { STATUS_APPROVED, useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({ username: '', password: '' })

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function fillTest() {
  form.username = 'merchant1'
  form.password = 'merchant123'
}

async function submit() {
  await formRef.value?.validate().catch(() => Promise.reject())
  loading.value = true
  try {
    const data = await login({ ...form })
    auth.setAuth(data.token, {
      merchantId: data.merchantId,
      merchantName: data.merchantName,
      avatar: data.avatar,
      status: data.status,
    })
    ElMessage.success('登录成功')
    // 未通过入驻审核的商户登录后只能查看审核状态（R3）
    router.push(data.status === STATUS_APPROVED ? '/' : '/review')
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-shell">
      <!-- 左侧：深咖暖调美食画报侧 -->
      <div class="brand-panel">
        <div class="brand-top">
          <span class="brand-pill">LUCKTAKEOUT · 食集</span>
          <h1>商户经营工作台</h1>
          <p>专注每一份热气腾腾的堂食级外卖</p>
        </div>

        <div class="photo-strip">
          <img :src="'/media/products/sichuan/shuizhu_pork.jpg'" alt="川菜" />
          <img :src="'/media/products/coffee/latte.jpg'" alt="咖啡" />
          <img :src="'/media/products/sushi/salmon_sushi.jpg'" alt="日料" />
        </div>

        <ul class="feature-list">
          <li><span class="dot"></span>新订单 15 秒实时站内信提醒</li>
          <li><span class="dot"></span>菜品库存、营业时段与退款闭环管理</li>
          <li><span class="dot"></span>ECharts 营收趋势与热销菜品数据看板</li>
        </ul>
      </div>

      <!-- 右侧：暖杏极简表单侧 -->
      <div class="form-panel">
        <div class="form-head">
          <h2>商家账号登录</h2>
          <p>请输入您的商户后台账号与密码</p>
        </div>

        <el-form ref="formRef" :model="form" :rules="rules" size="large" @keyup.enter="submit">
          <el-form-item prop="username">
            <el-input v-model="form.username" placeholder="商户用户名（如 merchant1）" />
          </el-form-item>
          <el-form-item prop="password">
            <el-input v-model="form.password" type="password" show-password placeholder="登录密码" />
          </el-form-item>
          <el-button type="primary" class="login-btn" :loading="loading" @click="submit">
            进入商户工作台
          </el-button>
        </el-form>

        <button type="button" class="test-btn" @click="fillTest">
          一键填充演示账号（merchant1 / merchant123）
        </button>
        <div class="login-tip">
          其他演示商户：merchant2 / coffee1 / noodle1 / fastfood1 / sushi1 等（统一密码 merchant123）
        </div>

        <div class="login-foot">
          还没有入驻食集？<router-link to="/register">立即提交商家入驻申请 →</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background:
    radial-gradient(80% 80% at 15% 15%, rgba(217, 83, 47, 0.06) 0%, transparent 60%),
    var(--canvas);
}

.login-shell {
  width: 820px;
  max-width: 100%;
  display: grid;
  grid-template-columns: 340px 1fr;
  background: var(--surface);
  border-radius: 22px;
  overflow: hidden;
  border: 1px solid var(--hairline-strong);
  box-shadow: var(--shadow-3);
}

@media (max-width: 760px) {
  .login-shell {
    grid-template-columns: 1fr;
    max-width: 420px;
  }
  .brand-panel {
    display: none;
  }
}

/* ---------- 左侧深咖品牌画报 ---------- */
.brand-panel {
  background: linear-gradient(165deg, #322a27 0%, #231f1d 100%);
  color: #fffaf5;
  padding: 36px 30px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 24px;
}

.brand-pill {
  display: inline-block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 1.4px;
  color: #f3b09c;
  background: rgba(217, 83, 47, 0.18);
  border: 1px solid rgba(243, 176, 156, 0.25);
  padding: 4px 10px;
  border-radius: 999px;
}

.brand-top h1 {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  margin: 16px 0 8px;
  color: #fffaf5;
}

.brand-top p {
  font-size: 13px;
  color: #c7bdb5;
  margin: 0;
  line-height: 1.6;
}

.photo-strip {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.photo-strip img {
  width: 100%;
  height: 76px;
  object-fit: cover;
  border-radius: 10px;
  border: 1px solid rgba(255, 250, 245, 0.12);
}

.feature-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 12.5px;
  color: #d6ccc2;
}

.feature-list li {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--brand-400);
  flex-shrink: 0;
}

/* ---------- 右侧表单区 ---------- */
.form-panel {
  padding: 42px 44px 36px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.form-head {
  margin-bottom: 26px;
}

.form-head h2 {
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 700;
  color: var(--ink-1);
  margin: 0 0 6px;
}

.form-head p {
  margin: 0;
  font-size: 13px;
  color: var(--ink-3);
}

.login-btn {
  width: 100%;
  height: 44px;
  margin-top: 6px;
  font-size: 15px;
  font-weight: 600;
  border-radius: 10px;
}

.test-btn {
  width: 100%;
  margin-top: 14px;
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px dashed var(--hairline-strong);
  background: #fffdf9;
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease;
}

.test-btn:hover {
  border-color: var(--brand-500);
  color: var(--brand-600);
}

.login-tip {
  margin-top: 10px;
  text-align: center;
  font-size: 11.5px;
  color: var(--ink-3);
  line-height: 1.5;
}

.login-foot {
  margin-top: 24px;
  padding-top: 18px;
  border-top: 1px solid var(--hairline);
  text-align: center;
  font-size: 13px;
  color: var(--ink-3);
}

.login-foot a {
  color: var(--brand-600);
  font-weight: 600;
  text-decoration: none;
}

.login-foot a:hover {
  text-decoration: underline;
}
</style>

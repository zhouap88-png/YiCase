<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const username = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

async function submit() {
  if (!username.value || !password.value) {
    error.value = '请输入用户名和密码'
    return
  }
  error.value = ''
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    const redirect = (route.query.redirect as string) || '/'
    router.push(redirect)
  } catch (e: any) {
    error.value = e?.response?.data?.detail || '登录失败,请检查用户名或密码'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen flex items-center justify-center bg-surface px-4">
    <div class="w-full max-w-sm">
      <div class="text-center mb-stack-xl">
        <h1 class="font-display text-[40px] font-bold tracking-tight text-on-surface">
          TestFlow
        </h1>
        <p class="mt-2 text-sm text-on-surface-variant">
          AI 驱动的测试用例生成与管理平台
        </p>
      </div>

      <form
        class="bg-surface-container-lowest border border-border-subtle rounded-xl p-inset-card space-y-stack-md"
        @submit.prevent="submit"
      >
        <div>
          <label class="block text-xs font-semibold text-on-surface-variant mb-1.5 uppercase tracking-wider">
            用户名
          </label>
          <input
            v-model="username"
            type="text"
            autocomplete="username"
            class="w-full h-10 px-3 border border-border-subtle rounded-lg text-sm focus:outline-none focus:border-primary-container focus:border-2 transition"
            placeholder="alice"
          />
        </div>
        <div>
          <label class="block text-xs font-semibold text-on-surface-variant mb-1.5 uppercase tracking-wider">
            密码
          </label>
          <input
            v-model="password"
            type="password"
            autocomplete="current-password"
            class="w-full h-10 px-3 border border-border-subtle rounded-lg text-sm focus:outline-none focus:border-primary-container focus:border-2 transition"
            placeholder="••••••••"
          />
        </div>

        <p v-if="error" class="text-sm text-error">{{ error }}</p>

        <button
          type="submit"
          :disabled="loading"
          class="w-full h-10 rounded-lg bg-primary-container text-on-primary-container font-medium text-sm hover:opacity-90 transition disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </form>

      <div class="mt-stack-md text-center">
        <router-link
          to="/demo"
          class="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
        >
          <span class="material-symbols-outlined text-[16px]">rocket_launch</span>
          一键体验(演示模式)
        </router-link>
      </div>

      <p class="mt-stack-sm text-center text-xs text-gray-neutral font-mono">
        TestFlow · rebuild in progress
      </p>
    </div>
  </div>
</template>

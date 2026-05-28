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
  <div class="min-h-screen flex items-center justify-center bg-surface relative overflow-hidden">
    <!-- 点阵纹理背景 -->
    <div class="absolute inset-0 grid-dots opacity-60 pointer-events-none" />

    <!-- 角部装饰线 -->
    <svg
      class="absolute top-0 left-0 w-24 h-24 text-line pointer-events-none"
      viewBox="0 0 96 96"
      fill="none"
      stroke="currentColor"
    >
      <path d="M0 24 L24 24 L24 0" stroke-width="1" />
    </svg>
    <svg
      class="absolute bottom-0 right-0 w-24 h-24 text-line pointer-events-none"
      viewBox="0 0 96 96"
      fill="none"
      stroke="currentColor"
    >
      <path d="M96 72 L72 72 L72 96" stroke-width="1" />
    </svg>

    <div class="relative w-full max-w-sm px-6">
      <div class="text-center mb-12">
        <div class="inline-flex items-center gap-2 mb-3">
          <span class="w-1 h-1 bg-ink" />
          <span class="text-[10px] tracking-widest text-ink-4 uppercase font-mono">testflow / login</span>
          <span class="w-1 h-1 bg-ink" />
        </div>
        <h1 class="text-[44px] font-bold tracking-tight text-ink leading-none">TestFlow</h1>
        <p class="mt-3 text-sm text-ink-4 tracking-wide">AI 驱动的测试用例平台</p>
      </div>

      <form
        class="border border-line bg-surface p-8 space-y-5"
        @submit.prevent="submit"
      >
        <div>
          <label class="block text-[10px] text-ink-3 mb-2 tracking-widest uppercase font-medium">
            用户名 / Username
          </label>
          <input
            v-model="username"
            type="text"
            autocomplete="username"
            class="w-full h-10 px-3 border border-line text-sm tracking-wide focus:outline-none focus:border-ink transition duration-150 placeholder:text-ink-5"
            placeholder="alice"
          />
        </div>
        <div>
          <label class="block text-[10px] text-ink-3 mb-2 tracking-widest uppercase font-medium">
            密码 / Password
          </label>
          <input
            v-model="password"
            type="password"
            autocomplete="current-password"
            class="w-full h-10 px-3 border border-line text-sm tracking-wide focus:outline-none focus:border-ink transition duration-150 placeholder:text-ink-5"
            placeholder="••••••••"
          />
        </div>

        <p v-if="error" class="text-xs text-danger tracking-wide">→ {{ error }}</p>

        <button
          type="submit"
          :disabled="loading"
          class="btn-active w-full h-11 border border-ink text-ink bg-white hover:bg-ink hover:text-white transition-all duration-150 text-sm font-medium tracking-widest uppercase disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {{ loading ? 'Signing in…' : 'Sign In →' }}
        </button>
      </form>

      <p class="mt-6 text-center text-[10px] text-ink-5 font-mono tracking-widest uppercase">
        TestFlow / rebuild in progress
      </p>
    </div>
  </div>
</template>

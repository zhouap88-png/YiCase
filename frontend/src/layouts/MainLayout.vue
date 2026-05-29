<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

onMounted(async () => {
  if (auth.isAuthenticated && !auth.user) {
    try {
      await auth.fetchMe()
    } catch {
      auth.logout()
      router.push({ name: 'login' })
    }
  }
})

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}

function avatarChar(): string {
  const name = auth.user?.full_name || auth.user?.username || 'U'
  return name.charAt(0).toUpperCase()
}

// 左侧主导航(设计稿:Dashboard / Active SOWs / Test Suites / Audit Log)
const sideNav = [
  { name: 'dashboard', to: '/', icon: 'dashboard', label: 'Dashboard', sub: '工作台' },
  { name: 'sow-upload', to: '/sow/upload', icon: 'description', label: 'Active SOWs', sub: 'SOW 文档' },
  { name: 'projects', to: '/', icon: 'biotech', label: 'Test Suites', sub: '测试套件' },
  { name: 'ai-settings', to: '/ai-settings', icon: 'tune', label: 'AI Config', sub: 'AI 配置' },
] as const

// 顶部 section tabs(随当前页高亮)
const topTabs = [
  { name: 'dashboard', to: '/', label: 'Workbench' },
  { name: 'sow-upload', to: '/sow/upload', label: 'Projects' },
  { name: 'ai-settings', to: '/ai-settings', label: 'AI Config' },
] as const

const currentName = computed(() => route.name as string)
</script>

<template>
  <div class="min-h-screen bg-background text-on-background">
    <!-- 左侧固定 App 导航栏 -->
    <aside class="fixed left-0 top-0 h-full w-72 flex flex-col p-gutter bg-white border-r border-border-subtle z-50">
      <RouterLink to="/" class="mb-stack-xl block">
        <h1 class="font-headline-md text-headline-md text-ink mb-1">TestFlow</h1>
        <p class="font-mono text-label-mono text-outline tracking-wide">AI Document Analysis</p>
      </RouterLink>

      <nav class="flex-1 space-y-1">
        <RouterLink
          v-for="item in sideNav"
          :key="item.label"
          :to="item.to"
          class="flex items-center gap-3 px-4 py-3 transition-all duration-200"
          :class="currentName === item.name
            ? 'bg-primary/5 text-primary border-r-2 border-primary font-semibold'
            : 'text-on-surface-variant hover:bg-gray-50'"
        >
          <span class="material-symbols-outlined text-[20px]">{{ item.icon }}</span>
          <span class="font-mono text-label-mono">{{ item.label }}</span>
        </RouterLink>
      </nav>

      <RouterLink
        to="/sow/upload"
        class="mt-auto bg-primary text-on-primary font-label-caps text-label-caps py-4 flex items-center justify-center gap-2 hover:shadow-lg transition-all active:scale-95"
      >
        <span class="material-symbols-outlined text-[20px]">add</span>
        New Analysis
      </RouterLink>
    </aside>

    <!-- 主内容区 -->
    <div class="ml-72 min-h-screen relative dot-pattern">
      <!-- 顶部 App Bar -->
      <header
        class="flex justify-between items-center w-full px-margin-page py-4 max-w-screen-2xl mx-auto border-b border-border-subtle sticky top-0 z-40"
        style="background: rgba(255, 255, 255, 0.8); backdrop-filter: blur(8px)"
      >
        <nav class="hidden md:flex items-center gap-6">
          <RouterLink
            v-for="tab in topTabs"
            :key="tab.label"
            :to="tab.to"
            class="font-label-caps text-label-caps pb-4 -mb-4 transition-colors duration-200"
            :class="currentName === tab.name
              ? 'text-primary border-b-2 border-primary'
              : 'text-on-surface-variant hover:text-primary'"
          >
            {{ tab.label }}
          </RouterLink>
        </nav>
        <div class="flex items-center gap-4">
          <button class="text-on-surface-variant hover:bg-gray-100 p-2 rounded-full transition-all">
            <span class="material-symbols-outlined text-[20px]">notifications</span>
          </button>
          <button
            class="h-9 w-9 rounded-full bg-ink text-white flex items-center justify-center text-sm font-semibold hover:opacity-80 transition active:scale-95"
            :title="`点击登出 · ${auth.user?.username ?? ''}`"
            @click="handleLogout"
          >
            {{ avatarChar() }}
          </button>
        </div>
      </header>

      <RouterView />
    </div>
  </div>
</template>

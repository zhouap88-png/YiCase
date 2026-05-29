<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { clearHeaderCrumbs, headerCrumbs } from '@/composables/appHeader'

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

// 路由切换时清空上一页设置的面包屑,回退到默认标题
watch(() => route.fullPath, () => clearHeaderCrumbs())

function handleLogout() {
  auth.logout()
  router.push({ name: 'login' })
}

function avatarChar(): string {
  const name = auth.user?.full_name || auth.user?.username || 'U'
  return name.charAt(0).toUpperCase()
}

// 左侧主导航(全中文,映射真实路由)
const sideNav = [
  { name: 'dashboard', to: '/', icon: 'dashboard', label: '工作台' },
  { name: 'sow-upload', to: '/sow/upload', icon: 'description', label: '上传分析' },
  { name: 'ai-settings', to: '/ai-settings', icon: 'tune', label: 'AI 配置' },
] as const

// 顶栏显示的当前页面名(上下文指示,不再重复导航)
const PAGE_TITLE: Record<string, string> = {
  dashboard: '工作台',
  workbench: '用例工作台',
  'sow-upload': '上传分析',
  'ai-settings': 'AI 配置',
}
const pageTitle = computed(() => PAGE_TITLE[route.name as string] || 'TestFlow')
const currentName = computed(() => route.name as string)
</script>

<template>
  <div class="min-h-screen bg-background text-on-background">
    <!-- 左侧固定 App 导航栏 -->
    <aside class="fixed left-0 top-0 h-full w-72 flex flex-col p-gutter bg-white border-r border-border-subtle z-50">
      <RouterLink to="/" class="mb-stack-xl block">
        <h1 class="font-headline-md text-headline-md text-ink mb-1">TestFlow</h1>
        <p class="font-mono text-label-mono text-outline tracking-wide">AI 文档分析</p>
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
          <span class="font-body-sm">{{ item.label }}</span>
        </RouterLink>
      </nav>

      <RouterLink
        to="/sow/upload"
        class="mt-auto bg-primary text-on-primary font-label-caps text-label-caps py-4 flex items-center justify-center gap-2 hover:shadow-lg transition-all active:scale-95"
      >
        <span class="material-symbols-outlined text-[20px]">add</span>
        新建分析
      </RouterLink>
    </aside>

    <!-- 主内容区 -->
    <div class="ml-72 min-h-screen relative dot-pattern">
      <!-- 顶部 App Bar:左=当前页标题(上下文),右=工具 -->
      <header
        class="flex justify-between items-center w-full px-margin-page py-4 max-w-screen-2xl mx-auto border-b border-border-subtle sticky top-0 z-40"
        style="background: rgba(255, 255, 255, 0.8); backdrop-filter: blur(8px)"
      >
        <div class="flex items-center gap-2 min-w-0">
          <!-- 页面设置了面包屑则用之(最后一项为标题),否则回退默认标题 -->
          <template v-if="headerCrumbs.length">
            <template v-for="(c, i) in headerCrumbs" :key="i">
              <RouterLink
                v-if="c.to && i < headerCrumbs.length - 1"
                :to="c.to"
                class="font-mono text-label-mono text-outline hover:text-ink shrink-0"
              >
                {{ c.label }}
              </RouterLink>
              <span
                v-else
                class="font-headline-md text-headline-md font-bold tracking-tight text-ink truncate"
              >
                {{ c.label }}
              </span>
              <span v-if="i < headerCrumbs.length - 1" class="text-gray-neutral shrink-0">/</span>
            </template>
          </template>
          <span v-else class="font-headline-md text-headline-md font-bold tracking-tight text-ink">
            {{ pageTitle }}
          </span>
        </div>
        <div class="flex items-center gap-4">
          <button class="text-on-surface-variant hover:bg-gray-100 p-2 rounded-full transition-all" title="通知">
            <span class="material-symbols-outlined text-[20px]">notifications</span>
          </button>
          <span class="font-body-sm text-on-surface-variant hidden md:inline">
            {{ auth.user?.full_name || auth.user?.username || '' }}
          </span>
          <button
            class="h-9 w-9 rounded-full bg-ink text-white flex items-center justify-center text-sm font-semibold hover:opacity-80 transition active:scale-95"
            title="点击登出"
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

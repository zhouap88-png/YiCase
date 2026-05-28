<script setup lang="ts">
import { onMounted } from 'vue'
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
</script>

<template>
  <div class="min-h-screen bg-surface">
    <header class="sticky top-0 z-30 border-b border-line bg-white/95 backdrop-blur">
      <div class="max-w-screen-2xl mx-auto px-margin-page h-14 flex items-center justify-between">
        <div class="flex items-center gap-10">
          <RouterLink to="/" class="flex items-center gap-2 font-bold text-base tracking-tight text-ink">
            <span class="w-2 h-2 border border-ink" />
            TestFlow
          </RouterLink>
          <nav class="flex items-center gap-1 text-sm">
            <RouterLink
              to="/"
              class="nav-item"
              :class="{ active: route.name === 'dashboard' }"
            >
              工作台
            </RouterLink>
            <RouterLink
              to="/sow/upload"
              class="nav-item"
              :class="{ active: route.name === 'sow-upload' }"
            >
              上传 SOW
            </RouterLink>
            <RouterLink
              to="/ai-settings"
              class="nav-item"
              :class="{ active: route.name === 'ai-settings' }"
            >
              AI 配置
            </RouterLink>
          </nav>
        </div>
        <div class="flex items-center gap-3">
          <span class="text-xs text-ink-4 font-mono tracking-wide hidden md:inline">
            {{ auth.user?.username ?? '' }}
          </span>
          <button
            class="btn-active w-8 h-8 border border-ink text-ink hover:bg-ink hover:text-white transition-all duration-150 flex items-center justify-center text-xs font-medium tracking-wider"
            :title="`点击登出 · ${auth.user?.username ?? ''}`"
            @click="handleLogout"
          >
            {{ avatarChar() }}
          </button>
        </div>
      </div>
    </header>

    <main>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.nav-item {
  position: relative;
  padding: 6px 14px;
  color: #525252;
  letter-spacing: 0.01em;
  transition: color 150ms;
}
.nav-item:hover {
  color: #0a0a0a;
}
.nav-item.active {
  color: #0a0a0a;
  font-weight: 600;
}
.nav-item.active::after {
  content: '';
  position: absolute;
  left: 14px;
  right: 14px;
  bottom: -17px;
  height: 1.5px;
  background: #0a0a0a;
}
</style>

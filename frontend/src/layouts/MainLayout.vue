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
    <header
      class="sticky top-0 z-30 border-b border-border-subtle backdrop-blur"
      style="background: rgba(250, 248, 255, 0.85)"
    >
      <div class="max-w-[1280px] mx-auto px-margin-page h-[60px] flex items-center justify-between">
        <div class="flex items-center gap-12">
          <RouterLink to="/" class="font-display font-bold text-[17px] tracking-tight">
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
        <div class="flex items-center gap-4">
          <button
            class="w-7 h-7 rounded-full bg-ink text-white flex items-center justify-center text-xs font-semibold hover:opacity-80 transition"
            :title="`${auth.user?.username ?? ''} · 点击登出`"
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
  padding: 6px 14px;
  color: #475569;
  border-radius: 9999px;
  transition: color 150ms;
}
.nav-item:hover {
  color: #0f172a;
}
.nav-item.active {
  color: #0f172a;
  font-weight: 600;
  position: relative;
}
.nav-item.active::after {
  content: '';
  position: absolute;
  left: 14px;
  right: 14px;
  bottom: -19px;
  height: 2px;
  background: #0f172a;
}
</style>

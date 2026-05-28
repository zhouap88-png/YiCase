<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as projectsApi from '@/api/projects'

const auth = useAuthStore()
const projects = ref<projectsApi.Project[]>([])
const loading = ref(false)

function greeting(): string {
  const h = new Date().getHours()
  if (h < 6) return '深夜'
  if (h < 12) return '上午'
  if (h < 18) return '下午'
  return '晚上'
}

function today(): string {
  const d = new Date()
  return `${d.getFullYear()} / ${String(d.getMonth() + 1).padStart(2, '0')} / ${String(d.getDate()).padStart(2, '0')}`
}

onMounted(async () => {
  loading.value = true
  try {
    projects.value = await projectsApi.listProjects()
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="max-w-screen-2xl mx-auto px-margin-page pt-stack-xl pb-stack-xl">
    <div class="flex items-center gap-3 text-xs text-gray-neutral mb-6 font-mono">
      <span>{{ today() }}</span>
      <span class="w-1 h-1 rounded-full bg-outline-variant"></span>
      <span>{{ greeting() }}好</span>
    </div>
    <h1 class="font-display text-[40px] md:text-[56px] font-bold leading-[1.1] tracking-tight max-w-3xl">
      {{ greeting() }}好,{{ auth.user?.full_name || auth.user?.username || 'TestFlow' }}。
      <br />
      <span class="text-gray-neutral">选一个项目继续。</span>
    </h1>

    <div class="mt-stack-xl">
      <div class="flex items-center justify-between mb-stack-md">
        <h2 class="text-xs font-bold text-outline uppercase tracking-wider">
          我的项目 <span class="font-mono">({{ projects.length }})</span>
        </h2>
        <RouterLink
          to="/sow/upload"
          class="px-4 py-2 bg-secondary-container text-on-secondary-container rounded-lg text-sm font-semibold hover:opacity-90 transition"
        >
          + 上传 SOW
        </RouterLink>
      </div>

      <div v-if="loading" class="text-on-surface-variant">加载中...</div>

      <div
        v-else-if="projects.length === 0"
        class="border border-border-subtle border-dashed rounded-xl p-inset-card text-center"
      >
        <p class="text-on-surface-variant mb-stack-sm">你还没有项目</p>
        <RouterLink
          to="/sow/upload"
          class="inline-block px-4 py-2 bg-primary-container text-on-primary-container rounded-lg text-sm font-medium"
        >
          上传 SOW 创建第一个项目
        </RouterLink>
      </div>

      <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-gutter">
        <RouterLink
          v-for="p in projects"
          :key="p.id"
          :to="`/projects/${p.id}/cases`"
          class="border border-border-subtle rounded-xl bg-surface-container-lowest p-inset-card hover:border-primary hover:shadow-sm transition group"
        >
          <h3 class="font-semibold text-ink group-hover:text-primary transition mb-2">
            {{ p.name }}
          </h3>
          <p v-if="p.description" class="text-sm text-on-surface-variant line-clamp-2">
            {{ p.description }}
          </p>
          <p v-else class="text-sm text-gray-neutral italic">无描述</p>
          <p class="text-xs text-gray-neutral font-mono mt-stack-sm">
            #{{ p.id }} · {{ new Date(p.updated_at).toLocaleDateString() }}
          </p>
        </RouterLink>
      </div>
    </div>
  </section>
</template>

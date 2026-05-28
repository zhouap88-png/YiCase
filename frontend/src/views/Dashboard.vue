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
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()} / ${pad(d.getMonth() + 1)} / ${pad(d.getDate())}`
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
    <!-- 顶部元信息 -->
    <div class="flex items-center gap-3 text-[10px] text-ink-4 mb-8 font-mono tracking-widest uppercase">
      <span>{{ today() }}</span>
      <span class="w-1 h-1 bg-ink-5" />
      <span>{{ greeting() }}</span>
      <span class="w-1 h-1 bg-ink-5" />
      <span>{{ auth.user?.username ?? '—' }}</span>
    </div>

    <!-- Hero -->
    <h1 class="text-5xl md:text-6xl font-bold leading-[1.05] tracking-tight max-w-3xl text-ink">
      {{ greeting() }}好,{{ auth.user?.full_name || auth.user?.username || 'TestFlow' }}。
      <br />
      <span class="text-ink-5">选一个项目继续。</span>
    </h1>

    <!-- 项目列表 -->
    <div class="mt-16">
      <div class="flex items-center justify-between mb-6">
        <h2 class="text-[10px] font-medium text-ink-3 uppercase tracking-widest flex items-center gap-3">
          <span>我的项目</span>
          <span class="font-mono text-ink-4">[ {{ projects.length }} ]</span>
        </h2>
        <RouterLink
          to="/sow/upload"
          class="btn-active inline-flex items-center gap-2 px-4 h-9 border border-ink text-ink hover:bg-ink hover:text-white transition-all duration-150 text-xs font-medium tracking-widest uppercase"
        >
          <span>Upload SOW</span>
          <span aria-hidden>→</span>
        </RouterLink>
      </div>

      <div v-if="loading" class="text-sm text-ink-4 font-mono tracking-wide">Loading…</div>

      <div
        v-else-if="projects.length === 0"
        class="border border-dashed border-line p-12 text-center"
      >
        <p class="text-ink-3 mb-4 text-sm">你还没有项目。</p>
        <RouterLink
          to="/sow/upload"
          class="btn-active inline-flex items-center gap-2 px-4 h-9 border border-ink text-ink hover:bg-ink hover:text-white transition text-xs tracking-widest uppercase"
        >
          Upload SOW →
        </RouterLink>
      </div>

      <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-0 border border-line">
        <RouterLink
          v-for="(p, idx) in projects"
          :key="p.id"
          :to="`/projects/${p.id}/cases`"
          class="block p-6 transition-colors duration-150 hover:bg-surface-2 group relative"
          :class="[
            idx % 3 !== 2 && 'lg:border-r lg:border-line',
            idx % 2 === 0 && 'md:border-r md:border-line lg:border-r',
            idx < projects.length - (projects.length % 3 || 3) && 'lg:border-b lg:border-line',
            idx < projects.length - (projects.length % 2 || 2) && 'md:border-b md:border-line',
          ]"
        >
          <div class="flex items-center justify-between mb-3">
            <span class="text-[10px] font-mono text-ink-4 tracking-widest">#{{ String(p.id).padStart(3, '0') }}</span>
            <span class="text-ink-5 text-xs opacity-0 group-hover:opacity-100 transition">→</span>
          </div>
          <h3 class="font-semibold text-ink text-base mb-2 tracking-tight">
            {{ p.name }}
          </h3>
          <p v-if="p.description" class="text-sm text-ink-3 line-clamp-2 leading-relaxed">
            {{ p.description }}
          </p>
          <p v-else class="text-sm text-ink-5 italic">无描述</p>
          <div class="mt-4 pt-4 border-t border-line-2 text-[10px] font-mono text-ink-4 tracking-widest uppercase">
            updated {{ new Date(p.updated_at).toLocaleDateString() }}
          </div>
        </RouterLink>
      </div>
    </div>
  </section>
</template>

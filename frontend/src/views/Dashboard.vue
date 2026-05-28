<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
</script>

<template>
  <section class="max-w-[1280px] mx-auto px-margin-page pt-stack-xl pb-stack-xl">
    <div class="flex items-center gap-3 text-xs text-gray-neutral mb-6 font-mono">
      <span>{{ new Date().toISOString().slice(0, 10) }}</span>
      <span class="w-1 h-1 rounded-full bg-outline-variant"></span>
      <span>下午好</span>
    </div>
    <h1 class="font-display text-[48px] md:text-[56px] font-bold leading-[1.1] tracking-tight max-w-3xl">
      下午好,{{ auth.user?.full_name || auth.user?.username || 'TestFlow' }}。
      <br />
      <span class="text-gray-neutral">即将实装,Week 3 阶段 2。</span>
    </h1>

    <div class="mt-stack-xl border border-border-subtle rounded-xl bg-surface-container-lowest p-inset-card">
      <p class="text-sm text-on-surface-variant">
        Dashboard 详细内容(统计、活动流、AI 助手对话框)将按 stitch 设计稿实装。
        当前阶段先打通 router + auth + layout 骨架。
      </p>
    </div>
  </section>
</template>

<script setup lang="ts">
defineProps<{ projectId: string }>()
</script>

<template>
  <section class="max-w-[1280px] mx-auto px-margin-page py-stack-xl">
    <h1 class="font-display text-[32px] font-bold tracking-tight">用例工作台</h1>
    <p class="mt-2 text-sm text-on-surface-variant font-mono">project_id: {{ projectId }}</p>
    <div class="mt-stack-md border border-border-subtle rounded-xl bg-surface-container-lowest p-inset-card">
      <p class="text-sm text-on-surface-variant">
        即将实装:状态过滤侧栏 + 紧凑表格(1000+ 用例不翻页)+ 详情抽屉 + 执行 tab
      </p>
    </div>
  </section>
</template>

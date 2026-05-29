<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import * as projectsApi from '@/api/projects'

const auth = useAuthStore()
const projects = ref<projectsApi.Project[]>([])
const summaries = ref<projectsApi.ProjectSummary[]>([])
const loading = ref(false)
const aiPrompt = ref('')

function greeting(): string {
  const h = new Date().getHours()
  if (h < 6) return '凌晨'
  if (h < 12) return '上午'
  if (h < 18) return '下午'
  return '晚上'
}

// 真实数据聚合的统计
const totalCases = computed(() =>
  summaries.value.reduce((sum, s) => sum + s.total_test_cases, 0),
)
const passRate = computed(() => {
  let passed = 0
  let executed = 0
  summaries.value.forEach((s) => {
    const r = s.by_execution_result || {}
    const p = r.passed || 0
    const notExec = r.not_executed || 0
    passed += p
    executed += s.total_test_cases - notExec
  })
  if (executed === 0) return null
  return ((passed / executed) * 100).toFixed(1)
})

const stats = computed(() => [
  { label: '活跃项目', value: String(projects.value.length), accent: '' },
  { label: '累计用例数', value: totalCases.value.toLocaleString(), accent: '' },
  {
    label: '通过率',
    value: passRate.value === null ? '—' : `${passRate.value}%`,
    accent: '',
    dot: true,
  },
  { label: 'AI 节省时间', value: `${Math.round(totalCases.value * 0.3)}h`, accent: 'text-secondary-container' },
])

onMounted(async () => {
  loading.value = true
  try {
    projects.value = await projectsApi.listProjects()
    summaries.value = await Promise.all(
      projects.value.map((p) => projectsApi.getProjectSummary(p.id).catch(() => null)),
    ).then((arr) => arr.filter((x): x is projectsApi.ProjectSummary => x !== null))
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="px-margin-page py-stack-xl max-w-screen-2xl mx-auto space-y-stack-xl">
    <!-- Hero -->
    <section class="flex flex-col md:flex-row md:items-end justify-between gap-6">
      <div>
        <h2 class="font-headline-xl text-headline-xl text-ink mb-2">
          {{ greeting() }}好,{{ auth.user?.full_name || auth.user?.username || 'TestFlow' }}
        </h2>
        <p class="font-body-lg text-body-lg text-outline">欢迎回到 TestFlow 智能分析中心。</p>
      </div>
      <div
        class="bg-primary-container text-on-primary-container px-inset-card py-6 shadow-sm border border-primary/10 flex flex-col items-center justify-center min-w-[300px]"
      >
        <span class="font-label-caps text-label-caps opacity-90 mb-1">今日 AI 成就</span>
        <span class="font-headline-lg text-headline-lg font-bold">{{ totalCases.toLocaleString() }} 个测试用例</span>
        <span class="font-mono text-label-mono mt-1 opacity-80">已成功自动生成</span>
      </div>
    </section>

    <!-- Stats Row -->
    <section class="grid grid-cols-1 md:grid-cols-4 gap-gutter">
      <div
        v-for="s in stats"
        :key="s.label"
        class="p-6 border border-border-subtle bg-white flex flex-col gap-2 hover:border-primary/30 transition-all shadow-sm"
      >
        <span class="font-label-caps text-label-caps text-outline">{{ s.label }}</span>
        <div class="flex items-baseline gap-2">
          <span v-if="s.dot" class="flex items-center gap-1.5">
            <span class="w-1.5 h-1.5 rounded-full bg-success"></span>
            <span class="font-headline-md text-headline-md">{{ s.value }}</span>
          </span>
          <span v-else class="font-headline-md text-headline-md" :class="s.accent">{{ s.value }}</span>
        </div>
      </div>
    </section>

    <!-- Main: 2 columns -->
    <section class="grid grid-cols-1 lg:grid-cols-12 gap-gutter">
      <!-- Left: 项目列表(替代设计稿的团队活动,用真实项目)-->
      <div class="lg:col-span-7 border border-border-subtle bg-white p-inset-card shadow-sm">
        <div class="flex justify-between items-center mb-6">
          <h3 class="font-headline-md text-headline-md">我的项目</h3>
          <span class="font-mono text-label-mono text-outline">{{ projects.length }} 个</span>
        </div>

        <div v-if="loading" class="text-outline text-body-sm py-8 text-center">加载中…</div>

        <div v-else-if="projects.length === 0" class="py-8 text-center">
          <p class="text-outline text-body-sm mb-4">还没有项目,上传 SOW 开始</p>
          <RouterLink
            to="/sow/upload"
            class="inline-flex items-center gap-2 bg-primary text-on-primary px-4 py-2 font-label-caps text-label-caps hover:shadow-lg transition active:scale-95"
          >
            <span class="material-symbols-outlined text-[18px]">add</span>
            上传 SOW
          </RouterLink>
        </div>

        <div v-else class="space-y-0">
          <RouterLink
            v-for="(p, idx) in projects"
            :key="p.id"
            :to="`/projects/${p.id}/cases`"
            class="flex gap-4 group py-4"
            :class="idx < projects.length - 1 ? 'border-b border-border-subtle' : ''"
          >
            <div class="mt-1">
              <span class="w-2 h-2 rounded-full bg-primary block"></span>
            </div>
            <div class="flex-1">
              <div class="flex justify-between items-start mb-1">
                <p class="font-body-md text-body-md">
                  <span class="font-bold group-hover:text-primary transition-colors">{{ p.name }}</span>
                </p>
                <span class="font-mono text-label-mono text-outline text-[11px]">
                  #{{ String(p.id).padStart(3, '0') }}
                </span>
              </div>
              <p v-if="p.description" class="text-body-sm text-on-surface-variant line-clamp-1">
                {{ p.description }}
              </p>
              <p v-else class="text-body-sm text-gray-neutral italic">无描述</p>
            </div>
          </RouterLink>
        </div>
      </div>

      <!-- Right: CTA + AI 助手 -->
      <div class="lg:col-span-5 space-y-gutter">
        <!-- Upload CTA(深色卡 + 橙色按钮)-->
        <div class="bg-ink p-inset-card text-white flex flex-col gap-6 relative overflow-hidden group shadow-lg">
          <div class="relative z-10">
            <h3 class="font-headline-md text-headline-md mb-2">开始新分析</h3>
            <p class="font-body-sm text-body-sm opacity-70 mb-6">
              上传您的工作说明书 (SOW),让 TestFlow 在几秒钟内提取需求并构建测试矩阵。
            </p>
            <RouterLink
              to="/sow/upload"
              class="w-full bg-secondary-container text-white font-label-caps text-label-caps py-4 flex items-center justify-center gap-2 hover:opacity-90 hover:shadow-lg transition-all active:scale-95"
            >
              <span class="material-symbols-outlined text-[20px]">cloud_upload</span>
              上传新 SOW
            </RouterLink>
          </div>
          <div class="absolute -right-10 -bottom-10 w-40 h-40 border border-white/10 rounded-full group-hover:scale-110 transition-transform duration-700"></div>
          <div class="absolute -right-5 -bottom-5 w-24 h-24 border border-white/10 rounded-full group-hover:scale-125 transition-transform duration-1000"></div>
        </div>

        <!-- AI 助手 -->
        <div class="border border-border-subtle bg-white p-inset-card flex flex-col shadow-sm">
          <div class="flex items-center gap-3 mb-6">
            <div class="w-8 h-8 bg-primary rounded flex items-center justify-center">
              <span class="material-symbols-outlined text-white text-[18px]">smart_toy</span>
            </div>
            <h3 class="font-headline-md text-headline-md">AI 助手</h3>
          </div>
          <div class="space-y-4">
            <div class="bg-gray-50 p-4 border border-border-subtle">
              <p class="font-body-sm text-body-sm italic text-on-surface-variant">
                "你可以问我:分析最近上传的 SOW 的风险点,或者为订单流程生成回归测试用例。"
              </p>
            </div>
            <div class="relative">
              <textarea
                v-model="aiPrompt"
                class="w-full border border-border-subtle focus:border-primary focus:ring-1 focus:ring-primary/20 p-4 font-body-sm min-h-[120px] resize-none transition-all outline-none"
                placeholder="输入指令,例如:生成 API 边界测试用例…"
              ></textarea>
              <button
                class="absolute bottom-4 right-4 bg-primary text-white p-2 rounded hover:opacity-90 transition-all shadow-md disabled:opacity-40"
                :disabled="!aiPrompt.trim()"
                title="AI 助手即将接入"
              >
                <span class="material-symbols-outlined text-[18px]">send</span>
              </button>
            </div>
            <div class="flex flex-wrap gap-2">
              <span
                v-for="chip in ['生成报告', '需求对齐', '代码导出']"
                :key="chip"
                class="px-3 py-1 border border-border-subtle font-mono text-[11px] text-outline cursor-pointer hover:bg-gray-50 hover:text-primary transition-colors"
              >
                {{ chip }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Footer -->
    <footer class="pt-12 border-t border-border-subtle flex flex-col md:flex-row justify-between items-center gap-6">
      <div class="flex items-center gap-4">
        <span class="font-mono text-label-mono text-outline">v2.0.0-rebuild</span>
        <span class="w-1.5 h-1.5 rounded-full bg-success"></span>
        <span class="font-mono text-label-mono text-outline">所有系统运行正常</span>
      </div>
    </footer>
  </div>
</template>

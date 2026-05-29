<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import * as projectsApi from '@/api/projects'
import * as testCasesApi from '@/api/testCases'
import * as executionsApi from '@/api/executions'

const props = defineProps<{ projectId: string }>()
const router = useRouter()
const pid = computed(() => Number(props.projectId))

const project = ref<projectsApi.Project | null>(null)
const summary = ref<projectsApi.ProjectSummary | null>(null)
const testCases = ref<testCasesApi.TestCaseListItem[]>([])
const loading = ref(false)

const filterModuleIds = ref<Set<number>>(new Set())
const filterStatuses = ref<Set<string>>(new Set())
const filterPriorities = ref<Set<string>>(new Set())
const filterExecutionResults = ref<Set<string>>(new Set())
const selectedIds = ref<Set<number>>(new Set())

// 抽屉 + 详情
const drawerOpen = ref(false)
const drawerCase = ref<testCasesApi.TestCaseListItem | null>(null)
const detail = ref<testCasesApi.TestCasePublic | null>(null)
const executions = ref<executionsApi.Execution[]>([])
const detailLoading = ref(false)
const recording = ref(false)

const modules = computed(() => {
  const map = new Map<number, string>()
  testCases.value.forEach((tc) => map.set(tc.module_id, tc.module_name))
  return Array.from(map.entries()).map(([id, name]) => ({ id, name }))
})

const filteredCases = computed(() =>
  testCases.value.filter((tc) => {
    if (filterModuleIds.value.size && !filterModuleIds.value.has(tc.module_id)) return false
    if (filterStatuses.value.size && !filterStatuses.value.has(tc.status)) return false
    if (filterPriorities.value.size && !filterPriorities.value.has(tc.priority)) return false
    if (filterExecutionResults.value.size) {
      const r = tc.latest_execution_result || 'not_executed'
      if (!filterExecutionResults.value.has(r)) return false
    }
    return true
  }),
)

async function loadAll() {
  loading.value = true
  try {
    const [proj, sum, cases] = await Promise.all([
      projectsApi.getProject(pid.value),
      projectsApi.getProjectSummary(pid.value),
      testCasesApi.listProjectTestCases(pid.value, { limit: 500 }),
    ])
    project.value = proj
    summary.value = sum
    testCases.value = cases
  } catch (e: any) {
    if (e?.response?.status === 404) router.push('/')
  } finally {
    loading.value = false
  }
}

onMounted(loadAll)
watch(() => props.projectId, loadAll)

function toggleSet<T>(set: Set<T>, value: T) {
  if (set.has(value)) set.delete(value)
  else set.add(value)
}

async function openDrawer(tc: testCasesApi.TestCaseListItem) {
  drawerCase.value = tc
  drawerOpen.value = true
  detail.value = null
  executions.value = []
  detailLoading.value = true
  try {
    const [d, ex] = await Promise.all([
      testCasesApi.getTestCase(tc.id),
      executionsApi.listExecutions(tc.id),
    ])
    detail.value = d
    executions.value = ex
  } finally {
    detailLoading.value = false
  }
}

function closeDrawer() {
  drawerOpen.value = false
}

async function record(result: 'passed' | 'failed' | 'blocked') {
  if (!drawerCase.value) return
  recording.value = true
  try {
    const ex = await executionsApi.recordExecution(drawerCase.value.id, { result })
    executions.value = [ex, ...executions.value]
    // 同步列表里的最近执行结果
    const row = testCases.value.find((t) => t.id === drawerCase.value!.id)
    if (row) {
      row.latest_execution_result = ex.result
      row.latest_executed_at = ex.executed_at
    }
    // 刷新 summary 进度
    summary.value = await projectsApi.getProjectSummary(pid.value)
  } finally {
    recording.value = false
  }
}

const STATUS_LABEL: Record<string, string> = {
  draft: '草稿', under_review: '待评审', approved: '已通过', rejected: '已拒绝',
}
const RESULT_LABEL: Record<string, string> = {
  passed: '通过', failed: '失败', blocked: '阻塞', skipped: '跳过', not_executed: '未执行',
}
function statusDot(s: string): string {
  return { approved: 'bg-success', under_review: 'bg-primary', rejected: 'bg-error', draft: 'bg-gray-neutral' }[s] || 'bg-gray-neutral'
}
function resultDot(r: string): string {
  return { passed: 'bg-success', failed: 'bg-error', blocked: 'bg-secondary-container', not_executed: 'bg-gray-neutral' }[r] || 'bg-gray-neutral'
}
function resultText(r: string | null): string {
  if (r === 'passed') return 'text-success'
  if (r === 'failed') return 'text-error'
  if (r === 'blocked') return 'text-secondary-container'
  return 'text-outline'
}
function resultLabel(r: string | null): string {
  return r ? RESULT_LABEL[r] || r : '—'
}
function priorityCls(p: string): string {
  return p === 'P0' ? 'text-error font-bold' : 'text-on-surface'
}
function relTime(iso: string): string {
  const d = (Date.now() - new Date(iso).getTime()) / 1000
  if (d < 60) return '刚刚'
  if (d < 3600) return `${Math.floor(d / 60)}分钟前`
  if (d < 86400) return `${Math.floor(d / 3600)}小时前`
  if (d < 604800) return `${Math.floor(d / 86400)}天前`
  return new Date(iso).toLocaleDateString()
}
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-69px)]">
    <!-- 面包屑 + 项目名 -->
    <div v-if="project" class="border-b border-border-subtle px-margin-page py-4 bg-white">
      <div class="max-w-screen-2xl mx-auto">
        <div class="flex items-center gap-2 text-xs text-gray-neutral font-mono mb-1.5">
          <RouterLink to="/" class="hover:text-ink">工作台</RouterLink>
          <span>/</span>
          <span>{{ project.name }}</span>
        </div>
        <h1 class="font-headline-md text-headline-md tracking-tight">{{ project.name }}</h1>
      </div>
    </div>

    <!-- 子导航 tabs -->
    <div class="border-b border-border-subtle px-margin-page bg-white">
      <div class="max-w-screen-2xl mx-auto flex items-center h-12 gap-8">
        <span class="font-label-caps text-label-caps text-on-surface-variant tracking-widest uppercase cursor-pointer hover:text-primary">Overview / 概览</span>
        <span class="font-label-caps text-label-caps text-primary border-b-2 border-primary h-full flex items-center tracking-widest uppercase">Cases / 测试用例</span>
        <span class="font-label-caps text-label-caps text-on-surface-variant tracking-widest uppercase cursor-pointer hover:text-primary">Documents / 文档</span>
        <span class="font-label-caps text-label-caps text-on-surface-variant tracking-widest uppercase cursor-pointer hover:text-primary">Settings / 设置</span>
      </div>
    </div>

    <!-- 工作区:过滤栏 + 表格 -->
    <main class="flex-1 flex overflow-hidden relative">
      <!-- 过滤侧栏 -->
      <aside class="w-60 border-r border-border-subtle bg-white overflow-y-auto p-gutter flex flex-col gap-8">
        <div class="space-y-3">
          <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">Modules / 模块</h3>
          <div class="flex flex-col gap-1">
            <label
              class="flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer transition-all"
              :class="filterModuleIds.size === 0 ? 'bg-blue-50 text-primary font-semibold' : 'hover:bg-slate-50 text-on-surface-variant'"
              @click="filterModuleIds = new Set()"
            >
              <span class="material-symbols-outlined text-[16px]">{{ filterModuleIds.size === 0 ? 'check_box' : 'check_box_outline_blank' }}</span>
              <span class="font-body-sm">All Modules / 全部</span>
            </label>
            <label
              v-for="m in modules"
              :key="m.id"
              class="flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer transition-all"
              :class="filterModuleIds.has(m.id) ? 'bg-blue-50 text-primary font-semibold' : 'hover:bg-slate-50 text-on-surface-variant'"
              @click="toggleSet(filterModuleIds, m.id)"
            >
              <span class="material-symbols-outlined text-[16px]">{{ filterModuleIds.has(m.id) ? 'check_box' : 'check_box_outline_blank' }}</span>
              <span class="font-body-sm truncate">{{ m.name }}</span>
            </label>
          </div>
        </div>

        <div class="space-y-3">
          <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">Status / 状态</h3>
          <div class="flex flex-col gap-1">
            <button
              v-for="s in ['draft', 'under_review', 'approved', 'rejected']"
              :key="s"
              class="flex items-center gap-2 text-body-sm px-2 py-1 transition-colors"
              :class="filterStatuses.has(s) ? 'text-primary font-semibold' : 'text-on-surface-variant hover:text-primary'"
              @click="toggleSet(filterStatuses, s)"
            >
              <span class="w-1.5 h-1.5 rounded-full" :class="statusDot(s)"></span>
              {{ STATUS_LABEL[s] }}
            </button>
          </div>
        </div>

        <div class="space-y-3">
          <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">Priority / 优先级</h3>
          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="p in ['P0', 'P1', 'P2', 'P3']"
              :key="p"
              class="font-mono text-label-mono px-2 py-2 border rounded-sm text-center transition-all"
              :class="filterPriorities.has(p) ? 'border-primary bg-blue-50 text-primary font-bold' : 'border-border-subtle bg-slate-50 text-outline hover:border-primary hover:bg-white'"
              @click="toggleSet(filterPriorities, p)"
            >
              {{ p }}
            </button>
          </div>
        </div>

        <div class="space-y-3">
          <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">Result / 结果</h3>
          <div class="flex flex-col gap-1">
            <button
              v-for="r in ['passed', 'failed', 'blocked', 'not_executed']"
              :key="r"
              class="flex items-center gap-2 text-body-sm px-2 py-1 transition-colors"
              :class="filterExecutionResults.has(r) ? 'text-primary font-semibold' : 'text-on-surface-variant hover:text-primary'"
              @click="toggleSet(filterExecutionResults, r)"
            >
              <span class="w-1.5 h-1.5 rounded-full" :class="resultDot(r)"></span>
              {{ RESULT_LABEL[r] }}
            </button>
          </div>
        </div>
      </aside>

      <!-- 表格区 -->
      <section class="flex-1 bg-white relative overflow-hidden flex flex-col">
        <!-- 表头 -->
        <div class="border-b border-border-subtle bg-white">
          <table class="w-full text-left border-collapse table-fixed">
            <thead>
              <tr class="font-label-caps text-label-caps text-outline uppercase">
                <th class="px-6 py-4 w-12"><input type="checkbox" class="rounded border-slate-300" /></th>
                <th class="px-4 py-4 w-24">ID</th>
                <th class="px-4 py-4 w-28">Module</th>
                <th class="px-4 py-4">Title</th>
                <th class="px-4 py-4 w-20">Priority</th>
                <th class="px-4 py-4 w-24">Status</th>
                <th class="px-4 py-4 w-24">Result</th>
                <th class="px-4 py-4 w-24">Updated</th>
              </tr>
            </thead>
          </table>
        </div>
        <!-- 表体 -->
        <div class="flex-1 overflow-y-auto">
          <table v-if="!loading && filteredCases.length" class="w-full text-left border-collapse table-fixed">
            <tbody class="divide-y divide-border-subtle">
              <tr
                v-for="tc in filteredCases"
                :key="tc.id"
                class="hover:bg-slate-50 transition-colors cursor-pointer group"
                :class="drawerCase?.id === tc.id ? 'bg-blue-50/40' : ''"
                @click="openDrawer(tc)"
              >
                <td class="px-6 py-4 w-12" @click.stop>
                  <input type="checkbox" class="rounded border-slate-300" :checked="selectedIds.has(tc.id)" @change="toggleSet(selectedIds, tc.id)" />
                </td>
                <td class="px-4 py-4 w-24 font-mono text-label-mono text-primary">{{ tc.code }}</td>
                <td class="px-4 py-4 w-28"><span class="font-mono text-label-mono px-2 py-0.5 border border-border-subtle bg-slate-50 rounded-sm text-outline truncate inline-block max-w-full">{{ tc.module_name }}</span></td>
                <td class="px-4 py-4 font-medium truncate text-ink">{{ tc.title }}</td>
                <td class="px-4 py-4 w-20"><span :class="priorityCls(tc.priority)" class="font-mono">{{ tc.priority }}</span></td>
                <td class="px-4 py-4 w-24">
                  <span class="flex items-center gap-1.5 text-body-sm text-on-surface-variant">
                    <span class="w-1.5 h-1.5 rounded-full" :class="statusDot(tc.status)"></span>{{ STATUS_LABEL[tc.status] || tc.status }}
                  </span>
                </td>
                <td class="px-4 py-4 w-24 font-semibold text-body-sm" :class="resultText(tc.latest_execution_result)">{{ resultLabel(tc.latest_execution_result) }}</td>
                <td class="px-4 py-4 w-24 text-outline text-body-sm">{{ relTime(tc.updated_at) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else-if="loading" class="p-stack-xl text-center text-outline text-body-sm">加载中…</div>
          <div v-else class="p-stack-xl text-center">
            <p class="text-on-surface-variant text-body-sm mb-1">暂无测试用例</p>
            <p class="text-gray-neutral text-label-mono font-mono">
              {{ testCases.length === 0 ? '上传 SOW 后 AI 自动生成' : '当前过滤条件无匹配' }}
            </p>
          </div>
        </div>

        <!-- 批量操作浮条 -->
        <Transition name="float">
          <div
            v-if="selectedIds.size > 0"
            class="absolute bottom-8 left-1/2 -translate-x-1/2 bg-white border border-slate-200 shadow-xl rounded-full px-6 py-3 flex items-center gap-6 z-40"
          >
            <span class="font-body-sm text-outline">已选 <span class="text-primary font-bold">{{ selectedIds.size }}</span> 条</span>
            <span class="h-4 w-px bg-slate-200"></span>
            <button class="flex items-center gap-1.5 text-body-sm text-ink hover:text-primary transition-colors">
              <span class="material-symbols-outlined text-[20px]">play_arrow</span> 执行
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-ink hover:text-primary transition-colors">
              <span class="material-symbols-outlined text-[20px]">download</span> 导出
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-error hover:opacity-80 transition-colors">
              <span class="material-symbols-outlined text-[20px]">delete</span> 删除
            </button>
          </div>
        </Transition>
      </section>

      <!-- 详情抽屉 -->
      <Transition name="drawer">
        <aside
          v-if="drawerOpen"
          class="fixed right-0 top-0 h-screen w-[480px] bg-white border-l border-border-subtle shadow-2xl z-[60] flex flex-col"
        >
          <div class="p-6 border-b border-border-subtle flex justify-between items-start">
            <div class="min-w-0">
              <h2 class="font-mono text-label-mono text-primary mb-1">{{ drawerCase?.code }}</h2>
              <h1 class="text-ink text-lg leading-tight font-semibold">{{ drawerCase?.title }}</h1>
            </div>
            <button class="p-2 hover:bg-slate-50 rounded-full transition" @click="closeDrawer">
              <span class="material-symbols-outlined">close</span>
            </button>
          </div>

          <div class="flex-1 overflow-y-auto p-8 space-y-10">
            <div v-if="detailLoading" class="text-outline text-body-sm">加载详情…</div>
            <template v-else>
              <!-- 元数据 -->
              <section>
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-4">Metadata / 元数据</h3>
                <div class="grid grid-cols-2 gap-y-4 gap-x-8">
                  <div>
                    <p class="font-label-caps text-label-caps text-gray-neutral mb-1">Priority</p>
                    <p class="text-body-sm font-semibold" :class="priorityCls(drawerCase?.priority || 'P2')">{{ drawerCase?.priority }}</p>
                  </div>
                  <div>
                    <p class="font-label-caps text-label-caps text-gray-neutral mb-1">Module</p>
                    <p class="text-body-sm font-semibold text-ink">{{ drawerCase?.module_name }}</p>
                  </div>
                  <div>
                    <p class="font-label-caps text-label-caps text-gray-neutral mb-1">Status</p>
                    <p class="text-body-sm text-ink flex items-center gap-1.5">
                      <span class="w-1.5 h-1.5 rounded-full" :class="statusDot(drawerCase?.status || 'draft')"></span>
                      {{ STATUS_LABEL[drawerCase?.status || 'draft'] }}
                    </p>
                  </div>
                  <div>
                    <p class="font-label-caps text-label-caps text-gray-neutral mb-1">Method</p>
                    <p class="text-body-sm text-ink">{{ detail?.design_method || '—' }}</p>
                  </div>
                </div>
              </section>

              <!-- 前置条件 -->
              <section v-if="detail?.preconditions">
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-4">Preconditions / 前置条件</h3>
                <div class="bg-slate-50 border border-border-subtle p-4 rounded-lg">
                  <p class="text-body-sm text-on-surface-variant whitespace-pre-line">{{ detail.preconditions }}</p>
                </div>
              </section>

              <!-- 步骤 -->
              <section v-if="detail?.steps?.length">
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-4">Steps / 测试步骤</h3>
                <div class="space-y-6">
                  <div v-for="(s, i) in detail.steps" :key="i" class="flex gap-4">
                    <span class="w-6 h-6 rounded-full bg-primary text-white flex items-center justify-center font-mono text-xs shrink-0 shadow-sm">{{ s.step ?? i + 1 }}</span>
                    <div>
                      <p class="text-body-md text-ink font-medium">{{ s.action }}</p>
                      <p v-if="s.expected" class="text-body-sm text-outline mt-1 italic">期待结果:{{ s.expected }}</p>
                    </div>
                  </div>
                </div>
              </section>

              <!-- 执行历史 -->
              <section>
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-4">
                  Executions / 执行历史 <span class="text-gray-neutral">({{ executions.length }})</span>
                </h3>
                <div v-if="executions.length === 0" class="text-body-sm text-gray-neutral italic">尚未执行</div>
                <div v-else class="space-y-2">
                  <div v-for="ex in executions" :key="ex.id" class="flex items-center justify-between bg-slate-50 border border-border-subtle px-3 py-2 rounded-lg">
                    <span class="flex items-center gap-2 text-body-sm font-semibold" :class="resultText(ex.result)">
                      <span class="w-1.5 h-1.5 rounded-full" :class="resultDot(ex.result)"></span>{{ RESULT_LABEL[ex.result] }}
                    </span>
                    <span class="text-label-mono font-mono text-gray-neutral">{{ ex.executed_by_name }} · {{ relTime(ex.executed_at) }}</span>
                  </div>
                </div>
              </section>
            </template>
          </div>

          <!-- 抽屉底部:记录执行 -->
          <div class="p-6 border-t border-border-subtle">
            <p class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-3">记录执行结果</p>
            <div class="flex gap-2">
              <button :disabled="recording" class="flex-1 py-3 bg-success text-white rounded-lg font-semibold hover:opacity-90 transition flex items-center justify-center gap-2 disabled:opacity-50" @click="record('passed')">
                <span class="material-symbols-outlined text-[20px]">check</span> 通过
              </button>
              <button :disabled="recording" class="flex-1 py-3 bg-error text-white rounded-lg font-semibold hover:opacity-90 transition flex items-center justify-center gap-2 disabled:opacity-50" @click="record('failed')">
                <span class="material-symbols-outlined text-[20px]">close</span> 失败
              </button>
              <button :disabled="recording" class="py-3 px-4 border border-border-subtle text-ink rounded-lg hover:bg-slate-50 transition disabled:opacity-50" @click="record('blocked')">
                阻塞
              </button>
            </div>
          </div>
        </aside>
      </Transition>

      <!-- 抽屉遮罩 -->
      <Transition name="fade">
        <div v-if="drawerOpen" class="fixed inset-0 bg-slate-900/10 backdrop-blur-[1px] z-[55]" @click="closeDrawer"></div>
      </Transition>
    </main>

    <!-- 橙色 FAB -->
    <RouterLink
      to="/sow/upload"
      class="fixed bottom-8 right-8 w-14 h-14 bg-secondary-container text-white rounded-full shadow-2xl flex items-center justify-center hover:scale-110 transition-transform z-50"
      title="上传 SOW"
    >
      <span class="material-symbols-outlined" style="font-variation-settings: 'FILL' 1">add</span>
    </RouterLink>
  </div>
</template>

<style scoped>
.drawer-enter-active, .drawer-leave-active { transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1); }
.drawer-enter-from, .drawer-leave-to { transform: translateX(100%); }
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
.float-enter-active, .float-leave-active { transition: all 150ms ease-out; }
.float-enter-from, .float-leave-to { opacity: 0; transform: translate(-50%, 8px); }
</style>

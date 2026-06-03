<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import * as projectsApi from '@/api/projects'
import * as testCasesApi from '@/api/testCases'
import * as executionsApi from '@/api/executions'
import * as autoApi from '@/api/interfaceAutomation'
import * as jobsApi from '@/api/jobs'
import { setHeaderCrumbs } from '@/composables/appHeader'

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

// 子导航 tab(客户端切换,不走路由)
type TabKey = 'overview' | 'cases' | 'documents' | 'automation' | 'settings'
const TABS: { key: TabKey; label: string }[] = [
  { key: 'overview', label: 'Overview / 概览' },
  { key: 'cases', label: 'Cases / 测试用例' },
  { key: 'documents', label: 'Documents / 文档' },
  { key: 'automation', label: '接口自动化' },
  { key: 'settings', label: 'Settings / 设置' },
]
const activeTab = ref<TabKey>('cases')
function switchTab(k: TabKey) {
  activeTab.value = k
  drawerOpen.value = false
  if (k === 'automation') loadAutomation()
}

// 抽屉 + 详情
const drawerOpen = ref(false)
const drawerCase = ref<testCasesApi.TestCaseListItem | null>(null)
const detail = ref<testCasesApi.TestCasePublic | null>(null)
const executions = ref<executionsApi.Execution[]>([])
const detailLoading = ref(false)
const recording = ref(false)

// 设置编辑
const editingSettings = ref(false)
const editName = ref('')
const editDesc = ref('')
const savingSettings = ref(false)

function startEditSettings() {
  editName.value = project.value?.name || ''
  editDesc.value = project.value?.description || ''
  editingSettings.value = true
}

async function saveSettings() {
  if (!editName.value.trim()) return
  savingSettings.value = true
  try {
    const updated = await projectsApi.updateProject(pid.value, {
      name: editName.value.trim(),
      description: editDesc.value.trim() || undefined,
    })
    project.value = updated
    editingSettings.value = false
    setHeaderCrumbs([{ label: '工作台', to: '/' }, { label: updated.name }])
  } finally {
    savingSettings.value = false
  }
}

// 全选/取消全选
const allFilteredSelected = computed(
  () => filteredCases.value.length > 0 && filteredCases.value.every((tc) => selectedIds.value.has(tc.id)),
)
function toggleSelectAll() {
  if (allFilteredSelected.value) {
    selectedIds.value = new Set()
  } else {
    selectedIds.value = new Set(filteredCases.value.map((tc) => tc.id))
  }
}

// 批量操作
async function batchExecute() {
  const ids = Array.from(selectedIds.value)
  if (!ids.length) return
  for (const id of ids) {
    try {
      await executionsApi.recordExecution(id, { result: 'passed' })
    } catch { /* skip individual failures */ }
  }
  // 同步列表
  for (const tc of testCases.value) {
    if (selectedIds.value.has(tc.id)) {
      tc.latest_execution_result = 'passed'
      tc.latest_executed_at = new Date().toISOString()
    }
  }
  summary.value = await projectsApi.getProjectSummary(pid.value)
  selectedIds.value = new Set()
}

function batchExport(format: 'csv' | 'xlsx' | 'pdf' = 'csv') {
  if (!pid.value) return
  const params = new URLSearchParams({ format })
  // 如果有选中行且不是全选,按选中的模块过滤;否则导出全部
  const url = `/api/projects/${pid.value}/test-cases/export?${params}`
  const token = localStorage.getItem('testflow.token')
  const a = document.createElement('a')
  a.href = url
  a.download = `test-cases-${project.value?.name || 'export'}.${format}`
  // 带 auth 的下载:用 fetch 拿 blob
  fetch(url, { headers: { Authorization: `Bearer ${token}` } })
    .then((res) => {
      if (!res.ok) throw new Error('导出失败')
      return res.blob()
    })
    .then((blob) => {
      const blobUrl = URL.createObjectURL(blob)
      if (format === 'pdf') {
        // PDF 实际是可打印 HTML,在新标签页打开(用户 Ctrl+P 存 PDF)
        window.open(blobUrl, '_blank')
      } else {
        a.href = blobUrl
        a.click()
      }
      URL.revokeObjectURL(blobUrl)
    })
    .catch((e) => alert(e.message || '导出失败'))
  selectedIds.value = new Set()
}

async function batchDelete() {
  const ids = Array.from(selectedIds.value)
  if (!ids.length) return
  if (!confirm(`确定删除选中的 ${ids.length} 条用例？此操作不可撤销。`)) return
  for (const id of ids) {
    try {
      await testCasesApi.deleteTestCase(id)
    } catch { /* skip individual failures */ }
  }
  testCases.value = testCases.value.filter((tc) => !selectedIds.value.has(tc.id))
  summary.value = await projectsApi.getProjectSummary(pid.value)
  selectedIds.value = new Set()
}

async function batchReview(status: 'approved' | 'rejected') {
  const ids = Array.from(selectedIds.value)
  if (!ids.length) return
  const label = status === 'approved' ? '通过' : '打回'
  const comment = prompt(`评审意见(可选,${label} ${ids.length} 条用例):`) || undefined
  if (comment === undefined) return // 用户点了取消
  try {
    const result = await testCasesApi.batchReview(ids, status, comment)
    // 更新本地状态
    for (const tc of testCases.value) {
      if (selectedIds.value.has(tc.id)) {
        tc.status = status
        tc.review_comment = comment || null
      }
    }
    alert(`已${label} ${result.updated} 条用例`)
  } catch (e: any) {
    alert(e?.response?.data?.detail || e?.message || '评审失败')
  }
  selectedIds.value = new Set()
}

async function batchOptimize() {
  const ids = Array.from(selectedIds.value)
  if (!ids.length) return
  // 从选中的用例提取不重复的 module_id
  const moduleIds = [...new Set(
    testCases.value.filter((tc) => selectedIds.value.has(tc.id)).map((tc) => tc.module_id)
  )]
  if (!moduleIds.length) return
  if (!confirm(`将对 ${moduleIds.length} 个模块的用例进行 AI 优化(步骤补全、质量提升),确定?`)) return
  try {
    const job = await jobsApi.startSowGeneration(project.value!.id, moduleIds, ['test_case_optimization'])
    alert(`优化任务已入队(Job #${job.id}),可在 Job 列表查看进度`)
  } catch (e: any) {
    alert(e?.response?.data?.detail || e?.message || '优化任务创建失败')
  }
  selectedIds.value = new Set()
}

// ── 接口自动化 ──
const specs = ref<autoApi.InterfaceSpec[]>([])
const endpoints = ref<autoApi.ApiEndpointListItem[]>([])
const uploadingSwagger = ref(false)
const swaggerFilterSpec = ref<number | null>(null)
const swaggerFilterMethod = ref<string | null>(null)
const selectedSpecDetail = ref<autoApi.InterfaceSpec | null>(null)
const matches = ref<autoApi.EndpointMatchDetail[]>([])
const matchingLoading = ref(false)
const scenarios = ref<autoApi.ScenarioPublic[]>([])
const scenarioLoading = ref(false)
const scenarioFilter = ref<'all' | 'contract' | 'business'>('all')

// 端点 ID → 匹配列表(快速查找)
const matchesByEndpoint = computed(() => {
  const map: Record<number, autoApi.EndpointMatchDetail[]> = {}
  for (const m of matches.value) {
    ;(map[m.endpoint_id] ??= []).push(m)
  }
  return map
})

// 过滤后的场景
const filteredScenarios = computed(() => {
  if (scenarioFilter.value === 'all') return scenarios.value
  return scenarios.value.filter((s) => s.scenario_type === scenarioFilter.value)
})

async function loadAutomation() {
  if (!pid.value) return
  const [s, ep, mt, sc] = await Promise.all([
    autoApi.listSpecs(pid.value),
    autoApi.listEndpoints(pid.value, {
      spec_id: swaggerFilterSpec.value ?? undefined,
      method: swaggerFilterMethod.value ?? undefined,
    }),
    autoApi.listMatches(pid.value),
    autoApi.listScenarios(pid.value),
  ])
  specs.value = s
  endpoints.value = ep
  matches.value = mt
  scenarios.value = sc
}

async function onAutoMatch() {
  if (!pid.value) return
  matchingLoading.value = true
  try {
    await autoApi.autoMatch(pid.value)
    matches.value = await autoApi.listMatches(pid.value)
  } catch (e: any) {
    alert(e?.response?.data?.detail || e?.message || '自动匹配失败')
  } finally {
    matchingLoading.value = false
  }
}

async function onDeleteMatch(matchId: number) {
  await autoApi.deleteMatch(matchId)
  matches.value = matches.value.filter((m) => m.id !== matchId)
}

async function onGenerateScenarios() {
  if (!pid.value) return
  scenarioLoading.value = true
  try {
    await autoApi.generateScenarios(pid.value)
    // 场景生成是异步 Job,轮询等待完成
    const poll = setInterval(async () => {
      if (!pid.value) return
      scenarios.value = await autoApi.listScenarios(pid.value)
      // 简单轮询:场景数变化就停止(实际应该轮询 Job 状态)
    }, 3000)
    setTimeout(() => { clearInterval(poll); scenarioLoading.value = false }, 60000)
  } catch (e: any) {
    alert(e?.response?.data?.detail || e?.message || '场景生成失败')
    scenarioLoading.value = false
  }
}

async function onDeleteScenario(scenarioId: number) {
  await autoApi.deleteScenario(scenarioId)
  scenarios.value = scenarios.value.filter((s) => s.id !== scenarioId)
}

async function onExportScripts() {
  if (!pid.value) return
  try {
    await autoApi.exportScripts(pid.value)
  } catch (e: any) {
    alert(e?.message || '导出失败')
  }
}

async function onSwaggerUpload(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  uploadingSwagger.value = true
  try {
    const resp = await autoApi.uploadSwagger(pid.value, file)
    specs.value = [resp.spec, ...specs.value]
    endpoints.value = [
      ...resp.endpoints.map((ep) => ({
        id: ep.id, spec_id: ep.spec_id, method: ep.method,
        path: ep.path, summary: ep.summary, tags: ep.tags,
      })),
      ...endpoints.value,
    ]
    selectedSpecDetail.value = resp.spec
  } catch (err: any) {
    alert(err?.response?.data?.detail || '上传失败')
  } finally {
    uploadingSwagger.value = false
    // reset input
    ;(e.target as HTMLInputElement).value = ''
  }
}

async function onDeleteSpec(specId: number) {
  if (!confirm('确定删除此接口规范及其所有端点？')) return
  await autoApi.deleteSpec(specId)
  specs.value = specs.value.filter((s) => s.id !== specId)
  endpoints.value = endpoints.value.filter((ep) => ep.spec_id !== specId)
  if (selectedSpecDetail.value?.id === specId) selectedSpecDetail.value = null
}

function methodColor(m: string): string {
  return { GET: 'text-success', POST: 'text-primary', PUT: 'text-secondary-container', DELETE: 'text-error', PATCH: 'text-outline' }[m.toUpperCase()] || 'text-outline'
}

// watch 过滤条件变化自动刷新端点
watch([swaggerFilterSpec, swaggerFilterMethod], () => {
  if (activeTab.value === 'automation') loadAutomation()
})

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
    // 项目上下文提到顶栏(避免页面内再占一行)
    setHeaderCrumbs([{ label: '工作台', to: '/' }, { label: proj.name }])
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

// 匹配端点数据(按 module_id 聚合,用于抽屉显示)
const drawerMatches = ref<autoApi.EndpointMatchDetail[]>([])

async function openDrawer(tc: testCasesApi.TestCaseListItem) {
  drawerCase.value = tc
  drawerOpen.value = true
  detail.value = null
  executions.value = []
  drawerMatches.value = []
  detailLoading.value = true
  try {
    const [d, ex] = await Promise.all([
      testCasesApi.getTestCase(tc.id),
      executionsApi.listExecutions(tc.id),
    ])
    detail.value = d
    executions.value = ex
    // 加载该模块的匹配端点(轻量,复用已有 API)
    if (pid.value) {
      try {
        const allMatches = await autoApi.listMatches(pid.value)
        // 按当前用例所在模块过滤(用 module_name 近似匹配)
        drawerMatches.value = allMatches.filter((m) =>
          testCases.value.some((t) => t.id === tc.id && t.module_id === tc.module_id &&
            // 通过 requirement_point 关联:这里简化为同模块的匹配都展示
            true
          )
        )
      } catch { /* 非关键,忽略 */ }
    }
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
  <div class="flex flex-col h-[calc(100vh-69px)] overflow-hidden">
    <!-- 子导航 tabs(固定,不随表格滚动;客户端切换) -->
    <div class="border-b border-border-subtle px-margin-page bg-white shrink-0">
      <div class="max-w-screen-2xl mx-auto flex items-center h-12 gap-8">
        <button
          v-for="t in TABS"
          :key="t.key"
          class="font-label-caps text-label-caps tracking-widest uppercase h-full flex items-center transition-colors whitespace-nowrap"
          :class="activeTab === t.key ? 'text-primary border-b-2 border-primary' : 'text-on-surface-variant hover:text-primary'"
          @click="switchTab(t.key)"
        >
          {{ t.label }}
        </button>
      </div>
    </div>

    <!-- 工作区:过滤栏 + 表格 -->
    <main class="flex-1 flex overflow-hidden relative min-h-0">
      <!-- Cases tab:过滤侧栏 + 表格 -->
      <template v-if="activeTab === 'cases'">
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
              <span class="material-symbols-outlined text-[16px] shrink-0">{{ filterModuleIds.size === 0 ? 'check_box' : 'check_box_outline_blank' }}</span>
              <span class="font-body-sm truncate min-w-0">All Modules / 全部</span>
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
      <section class="flex-1 bg-white relative overflow-hidden flex flex-col min-w-0">
        <!-- 表头 -->
        <div class="border-b border-border-subtle bg-white shrink-0">
          <table class="w-full text-left border-collapse table-fixed">
            <thead>
              <tr class="font-label-caps text-label-caps text-outline uppercase">
                <th class="px-6 py-4 w-12"><input type="checkbox" class="rounded border-slate-300" :checked="allFilteredSelected" @change="toggleSelectAll" /></th>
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
        <div class="flex-1 overflow-y-auto min-h-0">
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
            <button class="flex items-center gap-1.5 text-body-sm text-ink hover:text-primary transition-colors" @click="batchExecute">
              <span class="material-symbols-outlined text-[20px]">play_arrow</span> 执行
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-success hover:opacity-80 transition-colors" @click="batchReview('approved')">
              <span class="material-symbols-outlined text-[20px]">check_circle</span> 通过
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-error hover:opacity-80 transition-colors" @click="batchReview('rejected')">
              <span class="material-symbols-outlined text-[20px]">cancel</span> 打回
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-secondary hover:opacity-80 transition-colors" @click="batchOptimize">
              <span class="material-symbols-outlined text-[20px]">auto_fix_high</span> 优化
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-ink hover:text-primary transition-colors" @click="batchExport('csv')">
              <span class="material-symbols-outlined text-[20px]">download</span> CSV
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-ink hover:text-primary transition-colors" @click="batchExport('xlsx')">
              <span class="material-symbols-outlined text-[20px]">table_view</span> Excel
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-ink hover:text-primary transition-colors" @click="batchExport('pdf')">
              <span class="material-symbols-outlined text-[20px]">picture_as_pdf</span> PDF
            </button>
            <button class="flex items-center gap-1.5 text-body-sm text-error hover:opacity-80 transition-colors" @click="batchDelete">
              <span class="material-symbols-outlined text-[20px]">delete</span> 删除
            </button>
          </div>
        </Transition>
      </section>
      </template>

      <div v-else class="flex-1 overflow-y-auto min-h-0">
        <div class="max-w-screen-2xl mx-auto px-margin-page py-stack-xl space-y-stack-xl">
          <!-- 概览 / 文档 / 设置 面板 -->
          <!-- Overview / 概览(用已取的 summary 真实数据) -->
          <template v-if="activeTab === 'overview'">
            <h2 class="font-headline-md text-headline-md text-ink">概览</h2>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-gutter">
              <div class="p-6 border border-border-subtle bg-white shadow-sm">
                <p class="font-label-caps text-label-caps text-outline">用例总数</p>
                <p class="font-headline-md text-headline-md mt-1 text-ink">{{ summary?.total_test_cases ?? 0 }}</p>
              </div>
              <div class="p-6 border border-border-subtle bg-white shadow-sm">
                <p class="font-label-caps text-label-caps text-outline">执行进度</p>
                <p class="font-headline-md text-headline-md mt-1 text-ink">{{ Math.round((summary?.execution_progress ?? 0) * 100) }}%</p>
              </div>
              <div class="p-6 border border-border-subtle bg-white shadow-sm">
                <p class="font-label-caps text-label-caps text-outline">通过</p>
                <p class="font-headline-md text-headline-md mt-1 text-success">{{ summary?.by_execution_result?.passed ?? 0 }}</p>
              </div>
              <div class="p-6 border border-border-subtle bg-white shadow-sm">
                <p class="font-label-caps text-label-caps text-outline">失败</p>
                <p class="font-headline-md text-headline-md mt-1 text-error">{{ summary?.by_execution_result?.failed ?? 0 }}</p>
              </div>
            </div>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-gutter">
              <div class="p-6 border border-border-subtle bg-white shadow-sm space-y-3">
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">按状态</h3>
                <div v-for="(v, k) in (summary?.by_status || {})" :key="k" class="flex items-center justify-between text-body-sm">
                  <span class="flex items-center gap-2 text-on-surface-variant">
                    <span class="w-1.5 h-1.5 rounded-full" :class="statusDot(String(k))"></span>{{ STATUS_LABEL[String(k)] || k }}
                  </span>
                  <span class="font-mono text-label-mono text-ink">{{ v }}</span>
                </div>
              </div>
              <div class="p-6 border border-border-subtle bg-white shadow-sm space-y-3">
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">按执行结果</h3>
                <div v-for="(v, k) in (summary?.by_execution_result || {})" :key="k" class="flex items-center justify-between text-body-sm">
                  <span class="flex items-center gap-2 text-on-surface-variant">
                    <span class="w-1.5 h-1.5 rounded-full" :class="resultDot(String(k))"></span>{{ RESULT_LABEL[String(k)] || k }}
                  </span>
                  <span class="font-mono text-label-mono text-ink">{{ v }}</span>
                </div>
              </div>
            </div>
          </template>

          <!-- Documents / 文档(占位) -->
          <template v-else-if="activeTab === 'documents'">
            <h2 class="font-headline-md text-headline-md text-ink">文档</h2>
            <div class="border-2 border-dashed border-border-subtle bg-white p-stack-xl flex flex-col items-center justify-center text-center text-outline">
              <span class="material-symbols-outlined text-4xl mb-3">description</span>
              <p class="text-body-sm">SOW 文档管理即将上线。当前文档通过「上传分析」流程处理并提取需求。</p>
              <RouterLink to="/sow/upload" class="mt-4 inline-flex items-center gap-2 bg-primary text-on-primary px-4 py-2 font-label-caps text-label-caps hover:shadow-lg transition active:scale-95">
                <span class="material-symbols-outlined text-[18px]">upload</span> 上传新 SOW
              </RouterLink>
            </div>
          </template>

          <!-- 接口自动化 -->
          <template v-else-if="activeTab === 'automation'">
            <div class="flex items-center justify-between">
              <h2 class="font-headline-md text-headline-md text-ink">接口自动化</h2>
              <div class="flex items-center gap-3">
                <button
                  v-if="endpoints.length"
                  class="inline-flex items-center gap-2 border border-primary text-primary px-4 py-2 font-label-caps text-label-caps rounded-lg hover:bg-blue-50 transition active:scale-95 disabled:opacity-40"
                  :disabled="matchingLoading"
                  @click="onAutoMatch"
                >
                  <span class="material-symbols-outlined text-[18px]" :class="matchingLoading ? 'animate-spin' : ''">{{ matchingLoading ? 'progress_activity' : 'auto_fix_high' }}</span>
                  {{ matchingLoading ? '匹配中…' : '自动匹配需求点' }}
                </button>
                <button
                  v-if="matches.length"
                  class="inline-flex items-center gap-2 bg-primary text-on-primary px-4 py-2 font-label-caps text-label-caps rounded-lg hover:shadow-lg transition active:scale-95 disabled:opacity-40"
                  :disabled="scenarioLoading"
                  @click="onGenerateScenarios"
                >
                  <span class="material-symbols-outlined text-[18px]" :class="scenarioLoading ? 'animate-spin' : ''">{{ scenarioLoading ? 'progress_activity' : 'science' }}</span>
                  {{ scenarioLoading ? '生成中…' : '生成测试场景' }}
                </button>
                <button
                  v-if="scenarios.length"
                  class="inline-flex items-center gap-2 border border-success text-success px-4 py-2 font-label-caps text-label-caps rounded-lg hover:bg-green-50 transition active:scale-95"
                  @click="onExportScripts"
                >
                  <span class="material-symbols-outlined text-[18px]">download</span> 导出脚本
                </button>
                <label
                  class="inline-flex items-center gap-2 bg-primary text-on-primary px-4 py-2 font-label-caps text-label-caps rounded-lg hover:shadow-lg transition cursor-pointer active:scale-95"
                  :class="uploadingSwagger ? 'opacity-60 pointer-events-none' : ''"
                >
                  <span class="material-symbols-outlined text-[18px]">upload_file</span>
                  {{ uploadingSwagger ? '解析中…' : '上传 Swagger' }}
                  <input type="file" accept=".json,.yaml,.yml" class="hidden" @change="onSwaggerUpload" />
                </label>
              </div>
            </div>

            <!-- 已上传的 spec 列表 -->
            <div v-if="specs.length" class="space-y-3">
              <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">已导入的接口规范</h3>
              <div class="flex flex-wrap gap-2">
                <button
                  v-for="s in specs"
                  :key="s.id"
                  class="flex items-center gap-2 px-3 py-2 border rounded-lg text-body-sm transition-all"
                  :class="selectedSpecDetail?.id === s.id ? 'border-primary bg-blue-50 text-primary' : 'border-border-subtle bg-white hover:border-primary'"
                  @click="selectedSpecDetail = selectedSpecDetail?.id === s.id ? null : s"
                >
                  <span class="material-symbols-outlined text-[16px]">description</span>
                  <span class="truncate max-w-[200px]">{{ s.title || s.filename }}</span>
                  <span class="text-label-mono font-mono text-outline">{{ s.spec_version }}</span>
                  <span
                    class="material-symbols-outlined text-[14px] text-error hover:opacity-80 ml-1"
                    @click.stop="onDeleteSpec(s.id)"
                  >close</span>
                </button>
              </div>
            </div>

            <!-- 过滤条 -->
            <div v-if="endpoints.length || specs.length" class="flex items-center gap-4 flex-wrap">
              <select
                v-model="swaggerFilterSpec"
                class="border border-border-subtle rounded-lg px-3 py-2 text-body-sm bg-white focus:outline-none focus:border-primary"
              >
                <option :value="null">全部规范</option>
                <option v-for="s in specs" :key="s.id" :value="s.id">{{ s.title || s.filename }}</option>
              </select>
              <select
                v-model="swaggerFilterMethod"
                class="border border-border-subtle rounded-lg px-3 py-2 text-body-sm bg-white focus:outline-none focus:border-primary"
              >
                <option :value="null">全部方法</option>
                <option v-for="m in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']" :key="m" :value="m">{{ m }}</option>
              </select>
              <span class="text-body-sm text-outline">{{ endpoints.length }} 个端点</span>
            </div>

            <!-- 匹配统计 -->
            <div v-if="matches.length" class="flex items-center gap-4 text-body-sm text-outline">
              <span class="material-symbols-outlined text-[16px] text-success">link</span>
              已匹配 {{ new Set(matches.map(m => m.endpoint_id)).size }} 个端点 ↔ {{ new Set(matches.map(m => m.requirement_point_id)).size }} 个需求点
              <span class="text-gray-neutral">({{ matches.filter(m => m.match_source === 'manual').length }} 手动)</span>
            </div>

            <!-- 端点表格 -->
            <div v-if="endpoints.length" class="border border-border-subtle bg-white rounded-lg overflow-hidden">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="font-label-caps text-label-caps text-outline uppercase bg-slate-50 border-b border-border-subtle">
                    <th class="px-4 py-3 w-20">方法</th>
                    <th class="px-4 py-3">路径</th>
                    <th class="px-4 py-3 w-48">摘要</th>
                    <th class="px-4 py-3 w-32">标签</th>
                    <th class="px-4 py-3 w-64">匹配的需求点</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-border-subtle">
                  <tr v-for="ep in endpoints" :key="ep.id" class="hover:bg-slate-50 transition-colors">
                    <td class="px-4 py-3 w-20">
                      <span class="font-mono text-label-mono font-bold" :class="methodColor(ep.method)">{{ ep.method }}</span>
                    </td>
                    <td class="px-4 py-3 font-mono text-label-mono text-ink">{{ ep.path }}</td>
                    <td class="px-4 py-3 w-48 text-body-sm text-on-surface-variant truncate">{{ ep.summary || '—' }}</td>
                    <td class="px-4 py-3 w-32">
                      <span v-if="ep.tags?.length" class="flex flex-wrap gap-1">
                        <span v-for="t in ep.tags" :key="t" class="px-1.5 py-0.5 bg-slate-100 text-outline text-[10px] rounded font-mono">{{ t }}</span>
                      </span>
                      <span v-else class="text-outline text-body-sm">—</span>
                    </td>
                    <td class="px-4 py-3 w-64">
                      <div v-if="matchesByEndpoint[ep.id]?.length" class="flex flex-wrap gap-1">
                        <span
                          v-for="m in matchesByEndpoint[ep.id]"
                          :key="m.id"
                          class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-mono group"
                          :class="m.confidence >= 0.7 ? 'bg-green-50 text-green-700' : m.confidence >= 0.5 ? 'bg-yellow-50 text-yellow-700' : 'bg-slate-50 text-outline'"
                          :title="`${m.requirement_point_code} ${m.requirement_point_title} (${m.match_source}, 置信度 ${m.confidence})`"
                        >
                          {{ m.requirement_point_code }}
                          <span class="opacity-0 group-hover:opacity-100 cursor-pointer text-error" @click="onDeleteMatch(m.id)">×</span>
                        </span>
                      </div>
                      <span v-else class="text-outline text-body-sm">—</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- 场景清单 -->
            <div v-if="scenarios.length" class="space-y-3">
              <div class="flex items-center justify-between">
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider">
                  测试场景 ({{ filteredScenarios.length }})
                </h3>
                <div class="flex items-center gap-2">
                  <button
                    v-for="f in [{key:'all',label:'全部'},{key:'contract',label:'契约层'},{key:'business',label:'业务层'}]"
                    :key="f.key"
                    class="px-3 py-1 text-label-caps font-label-caps rounded transition"
                    :class="scenarioFilter === f.key ? 'bg-primary text-on-primary' : 'text-outline hover:bg-slate-100'"
                    @click="scenarioFilter = f.key as any"
                  >{{ f.label }}</button>
                </div>
              </div>
              <div class="border border-border-subtle bg-white rounded-lg overflow-hidden">
                <table class="w-full text-left border-collapse">
                  <thead>
                    <tr class="font-label-caps text-label-caps text-outline uppercase bg-slate-50 border-b border-border-subtle">
                      <th class="px-4 py-3 w-20">类型</th>
                      <th class="px-4 py-3">场景名称</th>
                      <th class="px-4 py-3 w-20">优先级</th>
                      <th class="px-4 py-3 w-24">断言数</th>
                      <th class="px-4 py-3 w-16">操作</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-border-subtle">
                    <tr v-for="s in filteredScenarios" :key="s.id" class="hover:bg-slate-50 transition-colors">
                      <td class="px-4 py-3 w-20">
                        <span
                          class="px-1.5 py-0.5 rounded text-[10px] font-mono"
                          :class="s.scenario_type === 'contract' ? 'bg-blue-50 text-blue-700' : 'bg-purple-50 text-purple-700'"
                        >{{ s.scenario_type === 'contract' ? '契约' : '业务' }}</span>
                      </td>
                      <td class="px-4 py-3">
                        <p class="text-body-sm text-ink">{{ s.name }}</p>
                        <p v-if="s.description" class="text-[11px] text-outline truncate">{{ s.description }}</p>
                      </td>
                      <td class="px-4 py-3 w-20">
                        <span class="font-mono text-label-mono" :class="s.priority === 'P0' ? 'text-error font-bold' : 'text-outline'">{{ s.priority }}</span>
                      </td>
                      <td class="px-4 py-3 w-24 text-body-sm text-outline">{{ s.assertions.length }} 条</td>
                      <td class="px-4 py-3 w-16">
                        <button class="p-1 hover:text-error transition-colors" title="删除" @click="onDeleteScenario(s.id)">
                          <span class="material-symbols-outlined text-[16px]">delete</span>
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- 空状态 -->
            <div v-if="!specs.length && !uploadingSwagger" class="border-2 border-dashed border-border-subtle bg-white p-stack-xl flex flex-col items-center justify-center text-center text-outline">
              <span class="material-symbols-outlined text-4xl mb-3">api</span>
              <p class="text-body-sm mb-1">上传 Swagger / OpenAPI 文件，自动解析接口端点</p>
              <p class="text-label-mono font-mono text-gray-neutral">支持 .json / .yaml 格式</p>
            </div>
          </template>

          <!-- Settings / 设置 -->
          <template v-else>
            <h2 class="font-headline-md text-headline-md text-ink">设置</h2>
            <div class="border border-border-subtle bg-white shadow-sm p-inset-card max-w-2xl space-y-5">
              <div>
                <p class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-1">项目名称</p>
                <template v-if="editingSettings">
                  <input
                    v-model="editName"
                    class="w-full border border-border-subtle rounded-lg px-3 py-2 text-body-md text-ink focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30"
                    placeholder="项目名称"
                  />
                </template>
                <p v-else class="text-body-md text-ink">{{ project?.name || '—' }}</p>
              </div>
              <div>
                <p class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-1">项目 ID</p>
                <p class="font-mono text-label-mono text-outline">#{{ String(project?.id ?? '').padStart(3, '0') }}</p>
              </div>
              <div>
                <p class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-1">描述</p>
                <template v-if="editingSettings">
                  <textarea
                    v-model="editDesc"
                    rows="3"
                    class="w-full border border-border-subtle rounded-lg px-3 py-2 text-body-sm text-ink focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30 resize-none"
                    placeholder="项目描述（可选）"
                  ></textarea>
                </template>
                <p v-else class="text-body-sm text-on-surface-variant">{{ project?.description || '无描述' }}</p>
              </div>
              <div class="flex items-center gap-3 pt-3 border-t border-border-subtle">
                <template v-if="editingSettings">
                  <button
                    class="px-4 py-2 bg-primary text-on-primary font-label-caps text-label-caps rounded-lg hover:shadow-md transition disabled:opacity-50"
                    :disabled="savingSettings || !editName.trim()"
                    @click="saveSettings"
                  >
                    {{ savingSettings ? '保存中…' : '保存' }}
                  </button>
                  <button
                    class="px-4 py-2 border border-border-subtle text-ink font-label-caps text-label-caps rounded-lg hover:bg-slate-50 transition"
                    :disabled="savingSettings"
                    @click="editingSettings = false"
                  >
                    取消
                  </button>
                </template>
                <template v-else>
                  <button
                    class="px-4 py-2 border border-border-subtle text-ink font-label-caps text-label-caps rounded-lg hover:bg-slate-50 transition"
                    @click="startEditSettings"
                  >
                    编辑
                  </button>
                  <span class="text-label-mono font-mono text-gray-neutral">点击编辑项目信息</span>
                </template>
              </div>
            </div>
          </template>
        </div>
      </div>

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

              <!-- 匹配的接口端点 -->
              <section v-if="drawerMatches.length">
                <h3 class="font-label-caps text-label-caps text-outline uppercase tracking-wider mb-4">
                  Matched Endpoints / 匹配的接口端点
                </h3>
                <div class="space-y-2">
                  <div v-for="m in drawerMatches.slice(0, 8)" :key="m.id" class="flex items-center gap-3 bg-slate-50 border border-border-subtle px-3 py-2 rounded-lg">
                    <span class="font-mono text-label-mono font-bold text-xs w-14 text-center shrink-0" :class="methodColor(m.endpoint_method)">{{ m.endpoint_method }}</span>
                    <span class="font-mono text-label-mono text-ink text-xs truncate flex-1">{{ m.endpoint_path }}</span>
                    <span class="px-1.5 py-0.5 rounded text-[10px] font-mono shrink-0" :class="m.confidence >= 0.7 ? 'bg-green-50 text-green-700' : 'bg-yellow-50 text-yellow-700'">{{ m.confidence }}</span>
                  </div>
                  <p v-if="drawerMatches.length > 8" class="text-label-mono text-gray-neutral text-xs">…还有 {{ drawerMatches.length - 8 }} 个</p>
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

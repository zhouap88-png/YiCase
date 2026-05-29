<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import * as projectsApi from '@/api/projects'
import * as testCasesApi from '@/api/testCases'

const props = defineProps<{ projectId: string }>()
const router = useRouter()
const pid = computed(() => Number(props.projectId))

const project = ref<projectsApi.Project | null>(null)
const summary = ref<projectsApi.ProjectSummary | null>(null)
const testCases = ref<testCasesApi.TestCaseListItem[]>([])
const loading = ref(false)

// 过滤状态(客户端过滤,因为列表已经全部加载)
const filterModuleIds = ref<Set<number>>(new Set())
const filterStatuses = ref<Set<string>>(new Set())
const filterPriorities = ref<Set<string>>(new Set())
const filterExecutionResults = ref<Set<string>>(new Set())

// 选中
const selectedIds = ref<Set<number>>(new Set())

// 抽屉
const drawerOpen = ref(false)
const drawerCase = ref<testCasesApi.TestCaseListItem | null>(null)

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
      const result = tc.latest_execution_result || 'not_executed'
      if (!filterExecutionResults.value.has(result)) return false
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
    if (e?.response?.status === 404) {
      router.push('/')
    }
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

function openDrawer(tc: testCasesApi.TestCaseListItem) {
  drawerCase.value = tc
  drawerOpen.value = true
}

function statusDotClass(status: string): string {
  return {
    approved: 'bg-success',
    under_review: 'bg-primary-container',
    rejected: 'bg-error',
    draft: 'bg-gray-neutral',
  }[status] || 'bg-gray-neutral'
}

const STATUS_LABEL: Record<string, string> = {
  draft: '草稿',
  under_review: '待评审',
  approved: '已通过',
  rejected: '已拒绝',
}

const RESULT_LABEL: Record<string, string> = {
  passed: '通过',
  failed: '失败',
  blocked: '阻塞',
  skipped: '跳过',
  not_executed: '未执行',
}

function statusLabel(s: string): string {
  return STATUS_LABEL[s] || s
}

function resultClass(result: string | null): string {
  if (result === 'passed') return 'text-success'
  if (result === 'failed') return 'text-error'
  if (result === 'blocked') return 'text-secondary-container'
  return 'text-outline'
}

function resultLabel(result: string | null): string {
  if (!result) return '—'
  return RESULT_LABEL[result] || result
}

function resultDotClass(r: string): string {
  return {
    passed: 'bg-success',
    failed: 'bg-error',
    blocked: 'bg-secondary-container',
    not_executed: 'bg-gray-neutral',
  }[r] || 'bg-gray-neutral'
}

function priorityClass(p: string): string {
  return p === 'P0' ? 'text-error font-bold' : 'text-on-surface'
}

function relativeTime(iso: string): string {
  const now = Date.now()
  const then = new Date(iso).getTime()
  const diff = (now - then) / 1000
  if (diff < 60) return '刚刚'
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`
  if (diff < 604800) return `${Math.floor(diff / 86400)} 天前`
  return new Date(iso).toLocaleDateString()
}
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-69px)]">
    <!-- Project header -->
    <div v-if="project" class="bg-surface border-b border-border-subtle px-margin-page py-4">
      <div class="max-w-screen-2xl mx-auto">
        <div class="flex items-center gap-2 text-xs text-gray-neutral font-mono mb-1.5">
          <RouterLink to="/" class="hover:text-ink">工作台</RouterLink>
          <span>/</span>
          <span>{{ project.name }}</span>
        </div>
        <h1 class="font-headline-md text-headline-md tracking-tight">{{ project.name }}</h1>
      </div>
    </div>

    <!-- Status bar -->
    <div v-if="summary" class="bg-surface border-b border-border-subtle px-margin-page py-3">
      <div class="max-w-screen-2xl mx-auto flex items-center gap-6 text-sm flex-wrap">
        <span class="flex items-center gap-2">
          <span class="text-on-surface-variant text-xs uppercase tracking-wider">总计</span>
          <span class="font-mono font-semibold text-base">{{ summary.total_test_cases }}</span>
        </span>
        <span
          v-for="(count, status) in summary.by_status"
          :key="status"
          class="flex items-center gap-1.5 text-on-surface-variant"
        >
          <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(String(status))"></span>
          {{ statusLabel(String(status)) }}
          <span class="font-mono text-xs">{{ count }}</span>
        </span>
        <span class="w-px h-4 bg-border-subtle"></span>
        <span class="flex items-center gap-2 text-on-surface-variant">
          <span class="text-xs uppercase tracking-wider">执行进度</span>
          <div class="w-32 h-1 bg-surface-container rounded-full overflow-hidden">
            <div
              class="h-full bg-ink transition-all"
              :style="{ width: `${summary.execution_progress * 100}%` }"
            ></div>
          </div>
          <span class="font-mono text-xs">{{ Math.round(summary.execution_progress * 100) }}%</span>
        </span>
      </div>
    </div>

    <!-- Main -->
    <div class="flex-1 flex overflow-hidden relative">
      <!-- Sidebar filters -->
      <aside class="w-64 bg-bg-off-white border-r border-border-subtle overflow-y-auto p-gutter space-y-stack-md">
        <div v-if="modules.length">
          <h3 class="text-xs font-bold text-outline uppercase tracking-wider mb-3">模块</h3>
          <div class="space-y-1.5">
            <label
              v-for="m in modules"
              :key="m.id"
              class="flex items-center gap-2 text-sm cursor-pointer hover:text-ink py-1"
            >
              <input
                type="checkbox"
                :checked="filterModuleIds.has(m.id)"
                class="rounded border-outline-variant"
                @change="toggleSet(filterModuleIds, m.id)"
              />
              <span :class="filterModuleIds.has(m.id) ? 'text-ink font-medium' : 'text-on-surface-variant'">{{ m.name }}</span>
            </label>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold text-outline uppercase tracking-wider mb-3">状态</h3>
          <div class="space-y-1.5">
            <label
              v-for="s in ['draft', 'under_review', 'approved', 'rejected']"
              :key="s"
              class="flex items-center gap-2 text-sm cursor-pointer hover:text-ink py-1"
            >
              <input
                type="checkbox"
                :checked="filterStatuses.has(s)"
                class="rounded border-outline-variant"
                @change="toggleSet(filterStatuses, s)"
              />
              <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(s)"></span>
              <span :class="filterStatuses.has(s) ? 'text-ink font-medium' : 'text-on-surface-variant'">{{ statusLabel(s) }}</span>
            </label>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold text-outline uppercase tracking-wider mb-3">优先级</h3>
          <div class="grid grid-cols-2 gap-2">
            <button
              v-for="p in ['P0', 'P1', 'P2', 'P3']"
              :key="p"
              class="py-1.5 border rounded-sm text-xs font-mono transition"
              :class="filterPriorities.has(p)
                ? 'border-primary text-primary bg-primary-fixed font-bold'
                : 'border-border-subtle text-on-surface-variant hover:border-outline'"
              @click="toggleSet(filterPriorities, p)"
            >
              {{ p }}
            </button>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold text-outline uppercase tracking-wider mb-3">执行结果</h3>
          <div class="space-y-1.5">
            <label
              v-for="r in ['passed', 'failed', 'blocked', 'not_executed']"
              :key="r"
              class="flex items-center gap-2 text-sm cursor-pointer hover:text-ink py-1"
            >
              <input
                type="checkbox"
                :checked="filterExecutionResults.has(r)"
                class="rounded border-outline-variant"
                @change="toggleSet(filterExecutionResults, r)"
              />
              <span class="w-1.5 h-1.5 rounded-full" :class="resultDotClass(r)"></span>
              <span :class="filterExecutionResults.has(r) ? 'text-ink font-medium' : 'text-on-surface-variant'">{{ RESULT_LABEL[r] }}</span>
            </label>
          </div>
        </div>
      </aside>

      <!-- Table -->
      <section class="flex-1 bg-surface-container-lowest flex flex-col overflow-hidden">
        <div class="flex-1 overflow-y-auto">
          <table v-if="!loading && filteredCases.length" class="w-full text-left">
            <thead class="sticky top-0 bg-bg-off-white border-b border-border-subtle text-xs text-outline uppercase tracking-wider">
              <tr class="h-10">
                <th class="px-4 w-10"><input type="checkbox" class="rounded" /></th>
                <th class="px-3 w-24">ID</th>
                <th class="px-3 w-28">模块</th>
                <th class="px-3">标题</th>
                <th class="px-3 w-16 text-center">P</th>
                <th class="px-3 w-24">状态</th>
                <th class="px-3 w-20">结果</th>
                <th class="px-3 w-20">更新</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-border-subtle">
              <tr
                v-for="tc in filteredCases"
                :key="tc.id"
                class="hover:bg-bg-off-white transition-colors cursor-pointer h-11"
                :class="drawerCase?.id === tc.id ? 'bg-primary-fixed/30' : ''"
                @click="openDrawer(tc)"
              >
                <td class="px-4 w-10" @click.stop>
                  <input
                    type="checkbox"
                    :checked="selectedIds.has(tc.id)"
                    class="rounded"
                    @change="toggleSet(selectedIds, tc.id)"
                  />
                </td>
                <td class="px-3 w-24 font-mono text-sm text-primary">{{ tc.code }}</td>
                <td class="px-3 w-28">
                  <span class="text-xs font-mono px-2 py-0.5 border border-border-subtle bg-bg-off-white rounded-sm">{{ tc.module_name }}</span>
                </td>
                <td class="px-3 font-medium text-ink truncate">{{ tc.title }}</td>
                <td class="px-3 w-16 text-center text-sm" :class="priorityClass(tc.priority)">{{ tc.priority }}</td>
                <td class="px-3 w-24 text-sm">
                  <span class="flex items-center gap-1.5">
                    <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(tc.status)"></span>
                    <span class="text-on-surface-variant">{{ statusLabel(tc.status) }}</span>
                  </span>
                </td>
                <td class="px-3 w-20 text-sm font-semibold" :class="resultClass(tc.latest_execution_result)">{{ resultLabel(tc.latest_execution_result) }}</td>
                <td class="px-3 w-20 text-xs text-outline">{{ relativeTime(tc.updated_at) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else-if="loading" class="p-stack-xl text-center text-on-surface-variant">加载中...</div>
          <div v-else class="p-stack-xl text-center text-on-surface-variant">
            <p class="mb-2">暂无测试用例</p>
            <p class="text-xs text-gray-neutral">
              {{ testCases.length === 0 ? '上传 SOW 文件后,AI 会自动生成' : '当前过滤条件下没有匹配的用例' }}
            </p>
          </div>
        </div>

        <!-- Batch action bar -->
        <div
          v-if="selectedIds.size > 0"
          class="absolute bottom-8 left-1/2 -translate-x-1/2 bg-white border border-border-subtle shadow-lg rounded-full px-6 py-3 flex items-center gap-6 z-40"
        >
          <span class="text-sm text-outline">已选 <span class="text-primary font-bold">{{ selectedIds.size }}</span> 条</span>
          <div class="h-4 w-px bg-border-subtle"></div>
          <button class="text-sm text-on-surface hover:text-primary transition">执行测试</button>
          <button class="text-sm text-on-surface hover:text-primary transition">导出</button>
          <button class="text-sm text-error hover:opacity-80 transition">删除</button>
        </div>
      </section>

      <!-- Drawer -->
      <Transition name="drawer">
        <aside
          v-if="drawerOpen"
          class="absolute right-0 top-0 h-full w-[480px] bg-white border-l border-border-subtle shadow-2xl z-50 flex flex-col"
        >
          <div class="p-6 border-b border-border-subtle flex justify-between items-start">
            <div class="min-w-0">
              <div class="font-mono text-sm text-primary mb-1">{{ drawerCase?.code }}</div>
              <h2 class="text-lg font-semibold leading-snug">{{ drawerCase?.title }}</h2>
              <div class="flex items-center gap-2 mt-2 text-xs text-on-surface-variant">
                <span class="font-mono px-1.5 py-0.5 border border-border-subtle bg-bg-off-white rounded-sm">{{ drawerCase?.module_name }}</span>
                <span :class="priorityClass(drawerCase?.priority || 'P2')">{{ drawerCase?.priority }}</span>
                <span class="flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(drawerCase?.status || 'draft')"></span>
                  {{ statusLabel(drawerCase?.status || 'draft') }}
                </span>
              </div>
            </div>
            <button
              class="p-2 hover:bg-bg-off-white rounded-full transition text-lg leading-none"
              @click="drawerOpen = false"
            >
              ×
            </button>
          </div>
          <div class="flex-1 overflow-y-auto p-6 text-sm text-on-surface-variant">
            <p>详情 / 执行历史 / 评审 三个 tab 将在 Week 3 阶段 3 实装</p>
            <p class="mt-stack-md text-xs font-mono text-gray-neutral">
              test_case_id: {{ drawerCase?.id }}
            </p>
          </div>
        </aside>
      </Transition>
    </div>
  </div>
</template>

<style scoped>
.drawer-enter-active,
.drawer-leave-active {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.drawer-enter-from,
.drawer-leave-to {
  transform: translateX(100%);
}
</style>

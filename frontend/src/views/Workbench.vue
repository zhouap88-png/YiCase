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

const filterModuleIds = ref<Set<number>>(new Set())
const filterStatuses = ref<Set<string>>(new Set())
const filterPriorities = ref<Set<string>>(new Set())
const filterExecutionResults = ref<Set<string>>(new Set())
const selectedIds = ref<Set<number>>(new Set())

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

function openDrawer(tc: testCasesApi.TestCaseListItem) {
  drawerCase.value = tc
  drawerOpen.value = true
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

function statusDotClass(s: string): string {
  return {
    approved: 'bg-success',
    under_review: 'bg-info',
    rejected: 'bg-danger',
    draft: 'bg-ink-5',
  }[s] || 'bg-ink-5'
}

function resultDotClass(r: string): string {
  return {
    passed: 'bg-success',
    failed: 'bg-danger',
    blocked: 'bg-warning',
    not_executed: 'bg-ink-5',
  }[r] || 'bg-ink-5'
}

function resultTextClass(r: string | null): string {
  if (r === 'passed') return 'text-success'
  if (r === 'failed') return 'text-danger'
  if (r === 'blocked') return 'text-warning'
  return 'text-ink-5'
}

function resultLabel(r: string | null): string {
  if (!r) return '—'
  return RESULT_LABEL[r] || r
}

function priorityClass(p: string): string {
  return p === 'P0' ? 'text-danger font-bold' : 'text-ink-2 font-medium'
}

function relativeTime(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000
  if (diff < 60) return 'just now'
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`
  if (diff < 604800) return `${Math.floor(diff / 86400)}d ago`
  return new Date(iso).toLocaleDateString()
}
</script>

<template>
  <div class="flex flex-col h-[calc(100vh-56px)]">
    <!-- Breadcrumb + Title -->
    <div v-if="project" class="border-b border-line px-margin-page py-5 bg-surface">
      <div class="max-w-screen-2xl mx-auto">
        <div class="flex items-center gap-2 text-[10px] text-ink-4 font-mono uppercase tracking-widest mb-2">
          <RouterLink to="/" class="hover:text-ink transition">工作台</RouterLink>
          <span class="text-ink-5">/</span>
          <span class="text-ink-3">{{ project.name }}</span>
        </div>
        <h1 class="text-2xl font-bold tracking-tight text-ink">{{ project.name }}</h1>
      </div>
    </div>

    <!-- Status bar -->
    <div v-if="summary" class="border-b border-line px-margin-page py-3 bg-surface-2">
      <div class="max-w-screen-2xl mx-auto flex items-center gap-6 text-xs flex-wrap font-mono tracking-wide">
        <span class="flex items-center gap-2 text-ink-3">
          <span class="uppercase tracking-widest text-ink-4">total</span>
          <span class="text-base font-semibold text-ink">{{ summary.total_test_cases }}</span>
        </span>
        <span
          v-for="(count, status) in summary.by_status"
          :key="status"
          class="flex items-center gap-1.5 text-ink-3"
        >
          <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(String(status))" />
          <span class="uppercase tracking-widest text-ink-4">{{ STATUS_LABEL[String(status)] || status }}</span>
          <span class="text-ink-2">{{ count }}</span>
        </span>
        <span class="w-px h-3 bg-line" />
        <span class="flex items-center gap-2 text-ink-3">
          <span class="uppercase tracking-widest text-ink-4">progress</span>
          <div class="w-32 h-px bg-line-strong relative">
            <div
              class="absolute left-0 top-0 h-px bg-ink transition-all duration-300"
              :style="{ width: `${summary.execution_progress * 100}%` }"
            />
          </div>
          <span>{{ Math.round(summary.execution_progress * 100) }}%</span>
        </span>
      </div>
    </div>

    <!-- Main: Sidebar + Table -->
    <div class="flex-1 flex overflow-hidden relative">
      <!-- Filter sidebar -->
      <aside class="w-60 bg-surface border-r border-line overflow-y-auto p-gutter space-y-stack-md">
        <div v-if="modules.length">
          <h3 class="text-[10px] font-medium text-ink-4 uppercase tracking-widest mb-3">— Modules</h3>
          <div class="space-y-1">
            <label
              v-for="m in modules"
              :key="m.id"
              class="flex items-center gap-2.5 text-sm cursor-pointer hover:text-ink py-1.5 transition"
            >
              <span
                class="w-3.5 h-3.5 border flex items-center justify-center transition"
                :class="filterModuleIds.has(m.id) ? 'border-ink bg-ink' : 'border-line hover:border-ink-3'"
              >
                <span v-if="filterModuleIds.has(m.id)" class="text-white text-[8px] leading-none">✓</span>
              </span>
              <input
                type="checkbox"
                :checked="filterModuleIds.has(m.id)"
                class="hidden"
                @change="toggleSet(filterModuleIds, m.id)"
              />
              <span :class="filterModuleIds.has(m.id) ? 'text-ink font-medium' : 'text-ink-3'">{{ m.name }}</span>
            </label>
          </div>
        </div>

        <div>
          <h3 class="text-[10px] font-medium text-ink-4 uppercase tracking-widest mb-3">— Status</h3>
          <div class="space-y-1">
            <label
              v-for="s in ['draft', 'under_review', 'approved', 'rejected']"
              :key="s"
              class="flex items-center gap-2.5 text-sm cursor-pointer hover:text-ink py-1.5 transition"
            >
              <span
                class="w-3.5 h-3.5 border flex items-center justify-center transition"
                :class="filterStatuses.has(s) ? 'border-ink bg-ink' : 'border-line hover:border-ink-3'"
              >
                <span v-if="filterStatuses.has(s)" class="text-white text-[8px] leading-none">✓</span>
              </span>
              <input type="checkbox" :checked="filterStatuses.has(s)" class="hidden" @change="toggleSet(filterStatuses, s)" />
              <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(s)" />
              <span :class="filterStatuses.has(s) ? 'text-ink font-medium' : 'text-ink-3'">{{ STATUS_LABEL[s] }}</span>
            </label>
          </div>
        </div>

        <div>
          <h3 class="text-[10px] font-medium text-ink-4 uppercase tracking-widest mb-3">— Priority</h3>
          <div class="grid grid-cols-4 gap-1">
            <button
              v-for="p in ['P0', 'P1', 'P2', 'P3']"
              :key="p"
              class="btn-active h-8 border text-xs font-mono tracking-wider transition-all duration-150"
              :class="filterPriorities.has(p)
                ? 'border-ink bg-ink text-white font-semibold'
                : 'border-line text-ink-3 hover:border-ink-3 hover:text-ink'"
              @click="toggleSet(filterPriorities, p)"
            >
              {{ p }}
            </button>
          </div>
        </div>

        <div>
          <h3 class="text-[10px] font-medium text-ink-4 uppercase tracking-widest mb-3">— Result</h3>
          <div class="space-y-1">
            <label
              v-for="r in ['passed', 'failed', 'blocked', 'not_executed']"
              :key="r"
              class="flex items-center gap-2.5 text-sm cursor-pointer hover:text-ink py-1.5 transition"
            >
              <span
                class="w-3.5 h-3.5 border flex items-center justify-center transition"
                :class="filterExecutionResults.has(r) ? 'border-ink bg-ink' : 'border-line hover:border-ink-3'"
              >
                <span v-if="filterExecutionResults.has(r)" class="text-white text-[8px] leading-none">✓</span>
              </span>
              <input type="checkbox" :checked="filterExecutionResults.has(r)" class="hidden" @change="toggleSet(filterExecutionResults, r)" />
              <span class="w-1.5 h-1.5 rounded-full" :class="resultDotClass(r)" />
              <span :class="filterExecutionResults.has(r) ? 'text-ink font-medium' : 'text-ink-3'">{{ RESULT_LABEL[r] }}</span>
            </label>
          </div>
        </div>
      </aside>

      <!-- Table -->
      <section class="flex-1 bg-surface flex flex-col overflow-hidden">
        <div class="flex-1 overflow-y-auto">
          <table v-if="!loading && filteredCases.length" class="w-full text-left">
            <thead class="sticky top-0 bg-surface-2 border-b border-line text-[10px] text-ink-4 uppercase tracking-widest font-medium">
              <tr class="h-9">
                <th class="px-4 w-10"><input type="checkbox" class="rounded-sm border-line" /></th>
                <th class="px-3 w-24">ID</th>
                <th class="px-3 w-28">Module</th>
                <th class="px-3">Title</th>
                <th class="px-3 w-12 text-center">P</th>
                <th class="px-3 w-24">Status</th>
                <th class="px-3 w-20">Result</th>
                <th class="px-3 w-20">Updated</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr
                v-for="tc in filteredCases"
                :key="tc.id"
                class="hover:bg-surface-2 transition-colors duration-150 cursor-pointer h-11 group"
                :class="drawerCase?.id === tc.id ? 'bg-surface-3' : ''"
                @click="openDrawer(tc)"
              >
                <td class="px-4 w-10" @click.stop>
                  <input
                    type="checkbox"
                    :checked="selectedIds.has(tc.id)"
                    class="rounded-sm border-line"
                    @change="toggleSet(selectedIds, tc.id)"
                  />
                </td>
                <td class="px-3 w-24 font-mono text-xs text-ink-2 tracking-wider">{{ tc.code }}</td>
                <td class="px-3 w-28">
                  <span class="text-[10px] font-mono px-1.5 py-0.5 border border-line text-ink-3 uppercase tracking-wider">{{ tc.module_name }}</span>
                </td>
                <td class="px-3 text-sm text-ink truncate group-hover:underline decoration-line decoration-1 underline-offset-4">{{ tc.title }}</td>
                <td class="px-3 w-12 text-center text-xs font-mono" :class="priorityClass(tc.priority)">{{ tc.priority }}</td>
                <td class="px-3 w-24 text-xs">
                  <span class="flex items-center gap-1.5 text-ink-3">
                    <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(tc.status)" />
                    {{ STATUS_LABEL[tc.status] || tc.status }}
                  </span>
                </td>
                <td class="px-3 w-20 text-xs font-medium tracking-wide" :class="resultTextClass(tc.latest_execution_result)">{{ resultLabel(tc.latest_execution_result) }}</td>
                <td class="px-3 w-20 text-[11px] text-ink-4 font-mono tracking-wide">{{ relativeTime(tc.updated_at) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else-if="loading" class="p-stack-xl text-center text-sm text-ink-4 font-mono tracking-wide">Loading…</div>
          <div v-else class="p-stack-xl text-center">
            <p class="text-sm text-ink-3 mb-2">No test cases</p>
            <p class="text-xs text-ink-5 font-mono tracking-wide">
              {{ testCases.length === 0 ? 'Upload SOW to auto-generate' : 'No match for current filters' }}
            </p>
          </div>
        </div>

        <!-- Floating action bar -->
        <Transition name="float">
          <div
            v-if="selectedIds.size > 0"
            class="absolute bottom-8 left-1/2 -translate-x-1/2 bg-white border border-ink px-5 h-11 flex items-center gap-5 z-40 font-mono text-xs tracking-wider uppercase"
          >
            <span class="text-ink-3">selected: <span class="text-ink font-bold">{{ selectedIds.size }}</span></span>
            <span class="w-px h-4 bg-line" />
            <button class="btn-active text-ink-2 hover:text-ink transition flex items-center gap-1.5">
              <span>▶</span> run test
            </button>
            <button class="btn-active text-ink-2 hover:text-ink transition">export</button>
            <button class="btn-active text-danger hover:opacity-70 transition">delete</button>
          </div>
        </Transition>
      </section>

      <!-- Drawer -->
      <Transition name="drawer">
        <aside
          v-if="drawerOpen"
          class="absolute right-0 top-0 h-full w-[480px] bg-white border-l border-line z-50 flex flex-col"
        >
          <div class="px-6 py-5 border-b border-line flex justify-between items-start">
            <div class="min-w-0">
              <div class="font-mono text-[11px] text-ink-4 mb-1.5 tracking-widest uppercase">{{ drawerCase?.code }}</div>
              <h2 class="text-base font-semibold leading-snug text-ink">{{ drawerCase?.title }}</h2>
              <div class="flex items-center gap-2 mt-3 text-[10px] font-mono tracking-wider uppercase">
                <span class="px-1.5 py-0.5 border border-line text-ink-3">{{ drawerCase?.module_name }}</span>
                <span :class="priorityClass(drawerCase?.priority || 'P2')">{{ drawerCase?.priority }}</span>
                <span class="flex items-center gap-1 text-ink-3">
                  <span class="w-1.5 h-1.5 rounded-full" :class="statusDotClass(drawerCase?.status || 'draft')" />
                  {{ STATUS_LABEL[drawerCase?.status || 'draft'] }}
                </span>
              </div>
            </div>
            <button
              class="btn-active w-7 h-7 border border-line hover:border-ink transition flex items-center justify-center text-ink-3 hover:text-ink"
              @click="drawerOpen = false"
            >
              ×
            </button>
          </div>
          <div class="flex-1 overflow-y-auto p-6">
            <p class="text-sm text-ink-3 leading-relaxed">详情 / 执行历史 / 评审 三个 tab 将在阶段 3 实装。</p>
            <p class="mt-4 text-[10px] font-mono text-ink-5 tracking-widest uppercase">
              ── test_case_id: {{ drawerCase?.id }} ──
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
  transition: transform 180ms cubic-bezier(0.4, 0, 0.2, 1);
}
.drawer-enter-from,
.drawer-leave-to {
  transform: translateX(100%);
}
.float-enter-active,
.float-leave-active {
  transition: all 150ms ease-out;
}
.float-enter-from,
.float-leave-to {
  opacity: 0;
  transform: translate(-50%, 8px);
}
</style>

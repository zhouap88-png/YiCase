<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as projectsApi from '@/api/projects'
import * as sowApi from '@/api/sow'
import * as jobsApi from '@/api/jobs'
import { setHeaderCrumbs } from '@/composables/appHeader'

const router = useRouter()

const STEPS = [
  { n: 1, label: '上传文档' },
  { n: 2, label: '确认解析' },
  { n: 3, label: '选择范围' },
  { n: 4, label: '生成测试' },
]
const step = ref(1)

// Step 1
const projectName = ref('')
const file = ref<File | null>(null)
const dragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

// 项目绑定:新建 or 选已有
const projectMode = ref<'new' | 'existing'>('new')
const selectedProjectId = ref<number | null>(null)
const projects = ref<projectsApi.Project[]>([])

onMounted(async () => {
  // 顶栏多级面包屑(与用例工作台一致)
  setHeaderCrumbs([{ label: '工作台', to: '/' }, { label: '上传 SOW' }])
  try {
    projects.value = await projectsApi.listProjects()
  } catch {
    /* 列表拉取失败不阻塞新建流程 */
  }
  restoreWizardState()
})

// ── 向导进度持久化(存 localStorage,刷新不丢) ──
const WIZARD_KEY = 'testflow.wizard'

function saveWizardState() {
  const state = {
    step: step.value,
    project: project.value,
    sowFile: sowFile.value,
    chapters: chapters.value,
    totalPoints: totalPoints.value,
    selectedChapters: Array.from(selectedChapters.value),
    confirmed: confirmed.value,
    selectedModules: Array.from(selectedModules.value),
  }
  try { localStorage.setItem(WIZARD_KEY, JSON.stringify(state)) } catch { /* quota */ }
}

function restoreWizardState() {
  try {
    const raw = localStorage.getItem(WIZARD_KEY)
    if (!raw) return
    const s = JSON.parse(raw)
    if (!s.step || s.step < 2) return
    step.value = s.step
    project.value = s.project
    sowFile.value = s.sowFile
    chapters.value = s.chapters || []
    totalPoints.value = s.totalPoints || 0
    selectedChapters.value = new Set(s.selectedChapters || [])
    confirmed.value = s.confirmed || []
    selectedModules.value = new Set(s.selectedModules || [])
  } catch { /* corrupted */ }
}

function clearWizardState() {
  try { localStorage.removeItem(WIZARD_KEY) } catch { /* ignore */ }
}

// 流程态
const busy = ref(false)
const errorMsg = ref('')
const project = ref<projectsApi.Project | null>(null)
const sowFile = ref<sowApi.SOWFile | null>(null)

// Step 2/3
const chapters = ref<sowApi.Chapter[]>([])
const totalPoints = ref(0)
const activeChapterIdx = ref(0)
const selectedChapters = ref<Set<number>>(new Set())
const confirmed = ref<sowApi.ConfirmedChapter[]>([])
const selectedModules = ref<Set<number>>(new Set())

// Step 4
const genLog = ref<string[]>([])
const genDone = ref(false)
const genCaseTotal = ref(0)
const genProgress = ref<{ current: number; total: number }>({ current: 0, total: 0 })
const genMsg = ref('')
const genJobId = ref<number | null>(null)
let pollTimer: ReturnType<typeof setInterval> | null = null

function pickFile() {
  fileInput.value?.click()
}
function onFileChange(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) file.value = f
}
function onDrop(e: DragEvent) {
  dragging.value = false
  const f = e.dataTransfer?.files?.[0]
  if (f) file.value = f
}

// Step 1 → 2:建项目/取已有项目 + 上传 + 解析
async function startUpload() {
  if (!file.value) {
    errorMsg.value = '请先选择文件'
    return
  }
  if (projectMode.value === 'existing' && !selectedProjectId.value) {
    errorMsg.value = '请选择一个已有项目'
    return
  }
  errorMsg.value = ''
  busy.value = true
  try {
    if (projectMode.value === 'existing' && selectedProjectId.value) {
      project.value = await projectsApi.getProject(selectedProjectId.value as number)
    } else {
      const name = projectName.value.trim() || file.value.name.replace(/\.[^.]+$/, '')
      project.value = await projectsApi.createProject({ name })
    }
    sowFile.value = await sowApi.uploadFile(project.value.id, file.value)
    if (sowFile.value.parse_status !== 'parsed') {
      throw new Error(sowFile.value.parse_error || '文档解析失败')
    }
    const res = await sowApi.parseChapters(sowFile.value.id)
    chapters.value = res.chapters
    totalPoints.value = res.total_points
    selectedChapters.value = new Set(chapters.value.map((_, i) => i))
    step.value = 2
    saveWizardState()
  } catch (e: any) {
    errorMsg.value = e?.response?.data?.detail || e?.message || '上传/解析失败'
  } finally {
    busy.value = false
  }
}

// Step 2 → 3:确认章节,建模块
async function confirmAnalysis() {
  if (!sowFile.value) return
  errorMsg.value = ''
  busy.value = true
  try {
    const picked = chapters.value.filter((_, i) => selectedChapters.value.has(i))
    confirmed.value = await sowApi.confirmChapters(sowFile.value.id, picked)
    selectedModules.value = new Set(confirmed.value.map((c) => c.module_id))
    step.value = 3
    saveWizardState()
  } catch (e: any) {
    errorMsg.value = e?.response?.data?.detail || e?.message || '确认失败'
  } finally {
    busy.value = false
  }
}

// Step 3 → 4:入队后台生成 Job,轮询进度(服务端执行,刷新/关页不影响)
async function startGeneration() {
  if (!project.value) return
  errorMsg.value = ''
  step.value = 4
  busy.value = true
  genLog.value = []
  genDone.value = false
  genCaseTotal.value = 0
  genProgress.value = { current: 0, total: 0 }
  genMsg.value = ''
  const targets = confirmed.value.filter((c) => selectedModules.value.has(c.module_id))
  try {
    const job = await jobsApi.startSowGeneration(
      project.value.id,
      targets.map((t) => t.module_id),
    )
    genJobId.value = job.id
    genLog.value = job.logs
    pollTimer = setInterval(pollJob, 1500)
  } catch (e: any) {
    genLog.value.push(`✗ 启动失败:${e?.response?.data?.detail || e?.message || '未知错误'}`)
    busy.value = false
  }
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

async function pollJob() {
  if (genJobId.value == null) return
  try {
    const job = await jobsApi.getJob(genJobId.value)
    genLog.value = job.logs
    genProgress.value = { current: job.progress_current, total: job.progress_total }
    genMsg.value = job.progress_message || ''
    if (job.status === 'succeeded') {
      stopPolling()
      genCaseTotal.value = Number(job.result?.test_cases_created ?? 0)
      genDone.value = true
      busy.value = false
    } else if (job.status === 'failed' || job.status === 'canceled') {
      stopPolling()
      if (job.error && !job.logs.some((l) => l.startsWith('✗'))) {
        genLog.value = [...job.logs, `✗ ${job.error}`]
      }
      busy.value = false
    }
  } catch {
    /* 单次轮询失败不致命,下个间隔重试;持续 401 由拦截器处理 */
  }
}

onBeforeUnmount(stopPolling)

function goWorkbench() {
  clearWizardState()
  if (project.value) router.push(`/projects/${project.value.id}/cases`)
}

const activeChapter = computed(() => chapters.value[activeChapterIdx.value] || null)
function toggleSet<T>(set: Set<T>, v: T) {
  if (set.has(v)) set.delete(v)
  else set.add(v)
}
</script>

<template>
  <div class="px-margin-page py-8 max-w-screen-2xl mx-auto pb-8">
    <!-- Stepper -->
    <div class="mb-8 flex items-center justify-center gap-8">
      <template v-for="(s, i) in STEPS" :key="s.n">
        <div class="flex flex-col items-center gap-2" :class="step >= s.n ? '' : 'opacity-40'">
          <div
            class="w-10 h-10 rounded-full border-2 flex items-center justify-center font-bold transition-all"
            :class="step >= s.n ? 'border-primary bg-primary text-white' : 'border-outline-variant text-outline'"
          >
            <span v-if="step > s.n" class="material-symbols-outlined text-[20px]">check</span>
            <span v-else>{{ s.n }}</span>
          </div>
          <span class="font-label-caps text-label-caps" :class="step >= s.n ? 'text-primary' : ''">{{ s.label }}</span>
        </div>
        <div v-if="i < STEPS.length - 1" class="h-px w-16 bg-border-subtle"></div>
      </template>
    </div>

    <p v-if="errorMsg" class="max-w-3xl mx-auto mb-4 text-sm text-error text-center">→ {{ errorMsg }}</p>

    <!-- Step 1: Upload -->
    <section v-if="step === 1" class="max-w-3xl mx-auto">
      <div class="mb-5">
        <label class="font-label-caps text-label-caps text-outline uppercase tracking-wider block mb-2">目标项目</label>
        <div class="flex gap-2 mb-3">
          <button
            type="button"
            class="px-4 py-2 border font-label-caps text-label-caps transition"
            :class="projectMode === 'new' ? 'border-primary bg-primary/5 text-primary' : 'border-border-subtle text-outline hover:bg-surface-container'"
            @click="projectMode = 'new'"
          >
            新建项目
          </button>
          <button
            type="button"
            class="px-4 py-2 border font-label-caps text-label-caps transition disabled:opacity-40"
            :class="projectMode === 'existing' ? 'border-primary bg-primary/5 text-primary' : 'border-border-subtle text-outline hover:bg-surface-container'"
            :disabled="projects.length === 0"
            @click="projectMode = 'existing'"
          >
            选择已有项目
          </button>
        </div>
        <input
          v-if="projectMode === 'new'"
          v-model="projectName"
          type="text"
          class="w-full h-11 px-4 border border-border-subtle rounded-lg focus:border-primary focus:ring-1 focus:ring-primary/20 outline-none transition"
          placeholder="项目名称(留空则用文件名)"
        />
        <select
          v-else
          v-model.number="selectedProjectId"
          class="w-full h-11 px-4 border border-border-subtle rounded-lg focus:border-primary outline-none transition bg-white"
        >
          <option :value="null" disabled>选择一个已有项目…</option>
          <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </div>

      <input ref="fileInput" type="file" accept=".pdf,.docx,.md,.txt" class="hidden" @change="onFileChange" />
      <div
        class="group border-2 border-dashed rounded-xl py-10 px-6 flex flex-col items-center justify-center transition-all cursor-pointer bg-white relative overflow-hidden"
        :class="dragging ? 'border-primary bg-blue-50/50' : 'border-border-subtle hover:border-primary hover:bg-surface-container'"
        @click="pickFile"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <div class="absolute inset-0 opacity-[0.03] pointer-events-none" style="background-image: radial-gradient(#2563eb 1px, transparent 1px); background-size: 24px 24px"></div>
        <div class="w-16 h-16 bg-surface-container rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
          <span class="material-symbols-outlined text-primary text-3xl">cloud_upload</span>
        </div>
        <h3 class="font-headline-md text-headline-md mb-2">{{ file ? file.name : '点击或拖拽文件到此处' }}</h3>
        <p class="text-on-surface-variant text-body-sm mb-4">支持 PDF, DOCX, MD 格式 (最大 50MB)</p>
        <div class="flex gap-3">
          <div v-if="file" class="px-4 py-2 bg-surface-container rounded-full font-mono text-label-mono text-outline">
            {{ (file.size / 1024).toFixed(0) }} KB
          </div>
          <div class="px-4 py-2 bg-primary text-white rounded-full font-mono text-label-mono shadow-sm">浏览文件</div>
        </div>
      </div>

      <div class="mt-8 flex justify-end">
        <button
          class="px-8 py-3 bg-primary text-white rounded-full font-label-caps text-label-caps shadow-md hover:opacity-90 transition active:scale-95 disabled:opacity-40 flex items-center gap-2"
          :disabled="!file || busy"
          @click="startUpload"
        >
          <span v-if="busy" class="material-symbols-outlined text-[18px] animate-spin">progress_activity</span>
          {{ busy ? 'AI 解析中…' : '下一步:解析文档' }}
        </button>
      </div>
    </section>

    <!-- Step 2: Confirm chapters -->
    <section v-else-if="step === 2">
      <div class="flex justify-between items-center mb-6">
        <div>
          <h2 class="font-headline-md text-headline-md text-ink">确认文档结构</h2>
          <p class="text-on-surface-variant">AI 已识别出 {{ chapters.length }} 个章节和 {{ totalPoints }} 个需求点</p>
        </div>
        <div class="flex gap-3">
          <button class="px-6 py-2 border border-border-subtle rounded-full font-label-caps text-label-caps hover:bg-surface-container transition" @click="step = 1">重新上传</button>
          <button
            class="px-6 py-2 bg-primary text-white rounded-full font-label-caps text-label-caps shadow-md hover:opacity-90 transition disabled:opacity-40"
            :disabled="busy || selectedChapters.size === 0"
            @click="confirmAnalysis"
          >
            {{ busy ? '处理中…' : '确认解析' }}
          </button>
        </div>
      </div>

      <div class="grid grid-cols-12 gap-8" style="height: calc(100vh - 320px)">
        <!-- 章节列表 -->
        <div class="col-span-4 border border-border-subtle rounded-xl bg-white overflow-hidden flex flex-col">
          <div class="p-4 border-b border-border-subtle font-mono text-label-mono flex justify-between">
            <span>识别到的章节</span>
            <span class="text-outline">已选 {{ selectedChapters.size }}/{{ chapters.length }}</span>
          </div>
          <div class="p-3 overflow-y-auto space-y-1">
            <div
              v-for="(ch, i) in chapters"
              :key="i"
              class="flex items-center gap-2 p-2 rounded-lg cursor-pointer transition"
              :class="activeChapterIdx === i ? 'bg-primary/5 border-l-2 border-primary' : 'hover:bg-surface-container'"
              @click="activeChapterIdx = i"
            >
              <input type="checkbox" :checked="selectedChapters.has(i)" class="rounded border-slate-300 shrink-0" @click.stop @change="toggleSet(selectedChapters, i)" />
              <span class="material-symbols-outlined text-sm text-outline shrink-0">folder</span>
              <span class="text-body-sm truncate flex-1 min-w-0" :class="activeChapterIdx === i ? 'font-medium text-primary' : ''">{{ ch.name }}</span>
              <span class="px-2 py-0.5 bg-secondary-container text-white text-[10px] rounded uppercase font-bold shrink-0">{{ ch.points.length }} 需求</span>
            </div>
          </div>
        </div>

        <!-- 需求点预览 -->
        <div class="col-span-8 border border-border-subtle rounded-xl bg-white overflow-hidden flex flex-col">
          <div class="p-4 border-b border-border-subtle">
            <h3 class="font-semibold text-ink">{{ activeChapter?.name }}</h3>
            <p class="text-body-sm text-outline">{{ activeChapter?.points.length }} 个需求点</p>
          </div>
          <div class="p-4 overflow-y-auto space-y-3">
            <div v-for="(p, i) in activeChapter?.points || []" :key="i" class="flex items-start gap-3 p-3 border border-border-subtle rounded-lg">
              <span class="font-mono text-label-mono text-outline mt-0.5">{{ String(i + 1).padStart(2, '0') }}</span>
              <p class="text-body-sm text-on-surface flex-1">{{ p.content }}</p>
              <span class="font-mono text-[10px]" :class="p.priority === 'P0' ? 'text-error font-bold' : 'text-outline'">{{ p.priority }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Step 3: Select scope -->
    <section v-else-if="step === 3" class="max-w-3xl mx-auto">
      <div class="text-center mb-10">
        <h2 class="font-headline-lg text-headline-lg text-ink mb-2">选择生成范围</h2>
        <p class="text-on-surface-variant">已创建 {{ confirmed.length }} 个模块,勾选需要生成测试用例的模块</p>
      </div>
      <div class="space-y-3">
        <label
          v-for="m in confirmed"
          :key="m.module_id"
          class="flex items-center gap-4 p-inset-card border rounded-lg cursor-pointer transition"
          :class="selectedModules.has(m.module_id) ? 'border-primary bg-primary/5' : 'border-border-subtle hover:border-primary/40'"
        >
          <input type="checkbox" :checked="selectedModules.has(m.module_id)" class="rounded border-slate-300 w-5 h-5" @change="toggleSet(selectedModules, m.module_id)" />
          <span class="material-symbols-outlined text-primary">biotech</span>
          <div class="flex-1">
            <h4 class="font-semibold text-ink">{{ m.name }}</h4>
            <p class="text-body-sm text-outline">{{ m.point_count }} 个需求点</p>
          </div>
        </label>
      </div>
      <div class="mt-10 flex justify-between">
        <button class="px-6 py-3 border border-border-subtle rounded-full font-label-caps text-label-caps hover:bg-surface-container transition" @click="goWorkbench">稍后生成</button>
        <button
          class="px-8 py-3 bg-primary text-white rounded-full font-label-caps text-label-caps shadow-md hover:opacity-90 transition active:scale-95 disabled:opacity-40"
          :disabled="selectedModules.size === 0"
          @click="startGeneration"
        >
          开始生成 ({{ selectedModules.size }} 个模块)
        </button>
      </div>
    </section>

    <!-- Step 4: Generate -->
    <section v-else-if="step === 4" class="max-w-3xl mx-auto">
      <div class="text-center mb-8">
        <div class="w-16 h-16 mx-auto mb-4 rounded-full flex items-center justify-center" :class="genDone ? 'bg-success/10' : 'bg-primary/10'">
          <span class="material-symbols-outlined text-3xl" :class="genDone ? 'text-success' : 'text-primary animate-pulse'">
            {{ genDone ? 'check_circle' : 'auto_awesome' }}
          </span>
        </div>
        <h2 class="font-headline-lg text-headline-lg text-ink mb-2">{{ genDone ? '生成完成' : 'AI 正在生成测试资产' }}</h2>
        <p class="text-on-surface-variant">{{ genDone ? `共生成 ${genCaseTotal} 个测试用例` : '生成需要数分钟,请勿关闭页面' }}</p>
      </div>

      <div class="border border-border-subtle rounded-xl bg-white overflow-hidden">
        <div class="p-4 border-b border-border-subtle font-mono text-label-mono text-outline">实时日志</div>
        <div class="p-4 font-mono text-label-mono space-y-1.5 max-h-80 overflow-y-auto">
          <div v-for="(line, i) in genLog" :key="i" :class="line.startsWith('  ✓') || line.startsWith('完成') ? 'text-success' : line.startsWith('✗') ? 'text-error' : 'text-on-surface-variant'">
            {{ line }}
          </div>
          <div v-if="busy" class="flex items-center gap-2 text-primary">
            <span class="material-symbols-outlined text-[16px] animate-spin">progress_activity</span>
            处理中…
            <span v-if="genProgress.total" class="text-on-surface-variant">{{ genProgress.current }}/{{ genProgress.total }}</span>
            <span v-if="genMsg" class="text-on-surface-variant">· {{ genMsg }}</span>
          </div>
        </div>
      </div>

      <div v-if="genDone" class="mt-10 flex justify-center">
        <button class="px-8 py-3 bg-primary text-white rounded-full font-label-caps text-label-caps shadow-md hover:opacity-90 transition active:scale-95 flex items-center gap-2" @click="goWorkbench">
          进入用例工作台
          <span class="material-symbols-outlined text-[18px]">arrow_forward</span>
        </button>
      </div>
    </section>
  </div>
</template>

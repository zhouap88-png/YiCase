<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import * as aiApi from '@/api/ai'
import {
  VENDOR_PRESETS,
  findVendorPreset,
  guessVendorByBaseUrl,
  CUSTOM_VENDOR_KEY,
} from '@/constants/vendors'

// 4 个任务的展示元数据(前端拥有 label/icon/顺序,与后端 task_key 对齐)
const TASK_META: Record<string, { label: string; en: string; desc: string; icon: string }> = {
  requirement_split: {
    label: '需求拆解器',
    en: 'Requirement Splitter',
    desc: '解析 SOW 原始文档并提取关键功能点',
    icon: 'call_split',
  },
  test_point_generation: {
    label: '测试点生成器',
    en: 'Test Point Generator',
    desc: '基于需求点自动推导多维测试场景',
    icon: 'schema',
  },
  test_case_design: {
    label: '用例设计器',
    en: 'Test Case Designer',
    desc: '为每个测试点设计详细可执行的用例',
    icon: 'fact_check',
  },
  test_case_optimization: {
    label: '用例优化器',
    en: 'Test Case Optimizer',
    desc: '克制性优化简陋用例(规划中,暂未接入流水线)',
    icon: 'auto_fix_high',
  },
}

const providers = ref<aiApi.Provider[]>([])
const models = ref<aiApi.AIModel[]>([])
const tasks = ref<aiApi.TaskConfig[]>([])
const loading = ref(false)
const error = ref('')

// 提示词编辑器状态
const editorOpen = reactive<Record<string, boolean>>({})
const promptDraft = reactive<Record<string, string>>({})
const savingTask = reactive<Record<string, boolean>>({})

const activeModels = computed(() => models.value.filter((m) => m.is_active))
const providerName = (id: number) => providers.value.find((p) => p.id === id)?.name || '—'

function statusDot(s: string): string {
  return { connected: 'bg-success', error: 'bg-secondary', unknown: 'bg-gray-neutral' }[s] || 'bg-gray-neutral'
}
function statusText(s: string): string {
  return { connected: '已连接', error: '异常', unknown: '待命' }[s] || s
}
function statusColor(s: string): string {
  return { connected: 'text-success', error: 'text-secondary', unknown: 'text-outline' }[s] || 'text-outline'
}

async function loadAll() {
  loading.value = true
  error.value = ''
  try {
    // 先 listTasks(惰性播种 .env 现有配置),再并行取服务商/模型,避免并发首访重复播种
    const ts = await aiApi.listTasks()
    const [ps, ms] = await Promise.all([aiApi.listProviders(), aiApi.listModels()])
    providers.value = ps
    models.value = ms
    tasks.value = ts
    ts.forEach((t) => {
      promptDraft[t.task_key] = t.system_prompt ?? ''
    })
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '加载失败'
  } finally {
    loading.value = false
  }
}
onMounted(loadAll)

// === 模型弹窗 ===
// 接入点(选已有 / 新建厂商)+ 模型名称(手填)+ 测试按钮(验证配置是否生效)。
const modelModal = reactive({
  open: false,
  id: null as number | null,
  busy: false,
  // 接入点
  providerMode: 'existing' as 'existing' | 'new',
  provider_id: null as number | null,
  // 新建接入点
  vendorKey: VENDOR_PRESETS[0].key,
  baseUrl: '',
  apiKey: '',
  // 模型
  name: '', // 展示名(留空则取模型名)
  model_name: '', // 模型 id(手填)
  vendor: '', // 厂商标签(编辑时显示)
  // 测试
  testing: false,
  testOk: null as boolean | null,
  testMsg: '',
})

function resetTest() {
  modelModal.testing = false
  modelModal.testOk = null
  modelModal.testMsg = ''
}

function openCreateModel() {
  const v = VENDOR_PRESETS[0]
  Object.assign(modelModal, {
    open: true,
    id: null,
    busy: false,
    providerMode: providers.value.length ? 'existing' : 'new',
    provider_id: providers.value[0]?.id ?? null,
    vendorKey: v.key,
    baseUrl: v.base_url,
    apiKey: '',
    name: '',
    model_name: '',
    vendor: '',
    testing: false,
    testOk: null,
    testMsg: '',
  })
}

function openEditModel(m: aiApi.AIModel) {
  Object.assign(modelModal, {
    open: true,
    id: m.id,
    busy: false,
    providerMode: 'existing',
    provider_id: m.provider_id,
    vendorKey: m.vendor || CUSTOM_VENDOR_KEY,
    baseUrl: '',
    apiKey: '',
    name: m.name,
    model_name: m.model_name,
    vendor: m.vendor,
    testing: false,
    testOk: null,
    testMsg: '',
  })
}

function setProviderMode(mode: 'existing' | 'new') {
  modelModal.providerMode = mode
  resetTest()
  if (mode === 'existing') {
    if (!modelModal.provider_id) modelModal.provider_id = providers.value[0]?.id ?? null
  } else {
    onVendorChange()
  }
}

// 选厂商 → 自动填 base_url(可改)
function onVendorChange() {
  const p = findVendorPreset(modelModal.vendorKey)
  if (p) modelModal.baseUrl = p.base_url
  resetTest()
}

// 当前上下文的模型名建议(datalist 用,非强制——用户仍可自由输入)
const modelSuggestions = computed<string[]>(() => {
  if (modelModal.providerMode === 'new') {
    return findVendorPreset(modelModal.vendorKey)?.models ?? []
  }
  const p = providers.value.find((x) => x.id === modelModal.provider_id)
  return findVendorPreset(guessVendorByBaseUrl(p?.base_url || ''))?.models ?? []
})

function providerDisplayName(): string {
  const p = findVendorPreset(modelModal.vendorKey)
  if (p && p.key !== CUSTOM_VENDOR_KEY) return p.label
  try {
    return new URL(modelModal.baseUrl).host
  } catch {
    return modelModal.baseUrl.trim() || '自定义接入点'
  }
}

// 测试当前配置是否生效:对填的 model_name 发一次极小 chat
async function runConfigTest() {
  if (!modelModal.model_name.trim()) {
    modelModal.testOk = false
    modelModal.testMsg = '请先填模型名称'
    return
  }
  if (modelModal.providerMode === 'new' && !modelModal.baseUrl.trim()) {
    modelModal.testOk = false
    modelModal.testMsg = '请先填 Base URL'
    return
  }
  modelModal.testing = true
  modelModal.testOk = null
  modelModal.testMsg = ''
  try {
    const query =
      modelModal.providerMode === 'existing' && modelModal.provider_id
        ? { provider_id: modelModal.provider_id, model_name: modelModal.model_name.trim() }
        : {
            base_url: modelModal.baseUrl.trim(),
            api_key: modelModal.apiKey,
            model_name: modelModal.model_name.trim(),
          }
    const r = await aiApi.testConfig(query)
    modelModal.testOk = r.status === 'connected'
    modelModal.testMsg =
      r.status === 'connected' ? `连通 · ${r.latency_ms ?? '?'}ms` : r.message
  } catch (e: any) {
    modelModal.testOk = false
    modelModal.testMsg = e?.response?.data?.detail || e?.message || '测试失败'
  } finally {
    modelModal.testing = false
  }
}

async function submitModel() {
  const modelName = modelModal.model_name.trim()
  if (!modelName) {
    error.value = '请填写模型名称'
    return
  }
  const displayName = modelModal.name.trim() || modelName
  modelModal.busy = true
  try {
    if (modelModal.id) {
      // 编辑:单条更新
      if (!modelModal.provider_id) {
        error.value = '请选择服务商'
        modelModal.busy = false
        return
      }
      await aiApi.updateModel(modelModal.id, {
        provider_id: modelModal.provider_id,
        name: displayName,
        model_name: modelName,
        vendor: modelModal.vendor.trim(),
      })
    } else {
      // 新建:必要时先建接入点,再建模型
      let providerId = modelModal.provider_id
      let vendorTag = ''
      if (modelModal.providerMode === 'new') {
        if (!modelModal.baseUrl.trim()) {
          error.value = '请填写 Base URL'
          modelModal.busy = false
          return
        }
        const created = await aiApi.createProvider({
          name: providerDisplayName(),
          base_url: modelModal.baseUrl.trim(),
          api_key: modelModal.apiKey,
        })
        providerId = created.id
        vendorTag = modelModal.vendorKey === CUSTOM_VENDOR_KEY ? '' : modelModal.vendorKey
      } else {
        if (!providerId) {
          error.value = '请选择或新建接入点'
          modelModal.busy = false
          return
        }
        const g = guessVendorByBaseUrl(
          providers.value.find((p) => p.id === providerId)?.base_url || '',
        )
        vendorTag = g === CUSTOM_VENDOR_KEY ? '' : g
      }
      await aiApi.createModel({
        provider_id: providerId,
        name: displayName,
        model_name: modelName,
        vendor: vendorTag,
      })
    }
    modelModal.open = false
    await loadAll()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '保存模型失败'
  } finally {
    modelModal.busy = false
  }
}
async function removeModel(m: aiApi.AIModel) {
  if (!confirm(`删除模型「${m.name}」?`)) return
  try {
    await aiApi.deleteModel(m.id)
    await loadAll()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '删除失败'
  }
}
const testing = reactive<Record<number, boolean>>({})
async function runTest(m: aiApi.AIModel) {
  testing[m.id] = true
  try {
    const r = await aiApi.testModel(m.id)
    const target = models.value.find((x) => x.id === m.id)
    if (target) {
      target.test_status = r.status
      target.test_message = r.message
      target.last_tested_at = r.tested_at
    }
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '连通测试失败'
  } finally {
    testing[m.id] = false
  }
}

// === 服务商弹窗 ===
const providerModal = reactive({
  open: false,
  id: null as number | null,
  name: '',
  base_url: '',
  api_key: '',
  busy: false,
})
function openProviderManager() {
  providerModal.open = true
  resetProviderForm()
}
function resetProviderForm() {
  Object.assign(providerModal, { id: null, name: '', base_url: '', api_key: '', busy: false })
}
function editProvider(p: aiApi.Provider) {
  Object.assign(providerModal, { id: p.id, name: p.name, base_url: p.base_url, api_key: p.api_key_masked, busy: false })
}
async function submitProvider() {
  if (!providerModal.name.trim() || !providerModal.base_url.trim()) {
    error.value = '请填写服务商名称与 Base URL'
    return
  }
  providerModal.busy = true
  try {
    const payload = {
      name: providerModal.name.trim(),
      base_url: providerModal.base_url.trim(),
      api_key: providerModal.api_key, // ••••开头/空 → 后端视为不改
    }
    if (providerModal.id) await aiApi.updateProvider(providerModal.id, payload)
    else await aiApi.createProvider(payload)
    resetProviderForm()
    await loadAll()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '保存服务商失败'
  } finally {
    providerModal.busy = false
  }
}
async function removeProvider(p: aiApi.Provider) {
  if (!confirm(`删除服务商「${p.name}」?其下模型会一并删除。`)) return
  try {
    await aiApi.deleteProvider(p.id)
    await loadAll()
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '删除失败'
  }
}

// === 任务映射 + 提示词 ===
async function changeTaskModel(t: aiApi.TaskConfig, ev: Event) {
  const val = (ev.target as HTMLSelectElement).value
  try {
    const updated = await aiApi.updateTask(t.task_key, { model_id: Number(val) })
    Object.assign(t, updated)
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '更新映射失败'
  }
}
async function savePrompt(t: aiApi.TaskConfig) {
  savingTask[t.task_key] = true
  try {
    const updated = await aiApi.updateTask(t.task_key, { system_prompt: promptDraft[t.task_key] })
    Object.assign(t, updated)
    promptDraft[t.task_key] = updated.system_prompt ?? ''
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '保存提示词失败'
  } finally {
    savingTask[t.task_key] = false
  }
}
function resetPrompt(t: aiApi.TaskConfig) {
  promptDraft[t.task_key] = ''
  savePrompt(t)
}
const promptDirty = (t: aiApi.TaskConfig) => (promptDraft[t.task_key] ?? '') !== (t.system_prompt ?? '')
</script>

<template>
  <div class="px-margin-page py-stack-xl max-w-screen-2xl mx-auto space-y-stack-xl pb-16">
    <!-- 页头 -->
    <div class="border-l-4 border-primary pl-6">
      <h2 class="font-headline-xl text-headline-xl text-ink mb-1">AI 配置中心</h2>
      <p class="font-body-lg text-body-lg text-outline">管理 AI 模型接入、任务映射与系统提示词调优。</p>
    </div>

    <p v-if="error" class="text-sm text-error">→ {{ error }}</p>

    <!-- AI 模型库 -->
    <section class="space-y-gutter">
      <div class="flex justify-between items-end">
        <h3 class="font-headline-md text-headline-md text-ink">AI 模型库</h3>
        <div class="flex items-center gap-4">
          <span class="font-mono text-label-mono text-outline">共 {{ activeModels.length }} 个活跃模型</span>
          <button
            class="px-4 py-2 border border-border-subtle font-label-caps text-label-caps text-outline hover:bg-gray-50 transition flex items-center gap-1"
            @click="openProviderManager"
          >
            <span class="material-symbols-outlined text-[16px]">dns</span> 管理服务商
          </button>
          <button
            class="px-4 py-2 bg-primary text-on-primary font-label-caps text-label-caps hover:shadow-lg transition active:scale-95 flex items-center gap-1 disabled:opacity-40"
            :disabled="providers.length === 0"
            @click="openCreateModel"
          >
            <span class="material-symbols-outlined text-[16px]">add</span> 添加模型
          </button>
        </div>
      </div>

      <div class="border border-border-subtle bg-white shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-gray-50 border-b border-border-subtle">
              <th class="px-6 py-3 font-label-caps text-label-caps text-outline uppercase tracking-wider">模型名称</th>
              <th class="px-6 py-3 font-label-caps text-label-caps text-outline uppercase tracking-wider">服务商</th>
              <th class="px-6 py-3 font-label-caps text-label-caps text-outline uppercase tracking-wider">模型 ID</th>
              <th class="px-6 py-3 font-label-caps text-label-caps text-outline uppercase tracking-wider">状态</th>
              <th class="px-6 py-3 font-label-caps text-label-caps text-outline uppercase tracking-wider text-right">操作</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border-subtle">
            <tr v-if="loading">
              <td colspan="5" class="px-6 py-8 text-center text-outline text-body-sm">加载中…</td>
            </tr>
            <tr v-else-if="models.length === 0">
              <td colspan="5" class="px-6 py-8 text-center text-outline text-body-sm">
                还没有模型,先「管理服务商」添加一个接入点,再「添加模型」。
              </td>
            </tr>
            <tr v-for="m in models" :key="m.id" class="hover:bg-gray-50/60 transition-colors" :class="m.is_active ? '' : 'opacity-50'">
              <td class="px-6 py-4 font-body-md text-ink font-semibold">{{ m.name }}</td>
              <td class="px-6 py-4 font-body-md text-on-surface-variant">{{ providerName(m.provider_id) }}</td>
              <td class="px-6 py-4 font-mono text-label-mono text-outline">{{ m.model_name }}</td>
              <td class="px-6 py-4">
                <div class="flex items-center gap-2" :title="m.test_message || ''">
                  <span class="w-2 h-2 rounded-full" :class="statusDot(m.test_status)"></span>
                  <span class="font-mono text-label-mono" :class="statusColor(m.test_status)">{{ statusText(m.test_status) }}</span>
                </div>
              </td>
              <td class="px-6 py-4">
                <div class="flex items-center justify-end gap-1 text-outline">
                  <button class="p-1.5 hover:text-primary transition-colors disabled:opacity-40" title="连通测试" :disabled="testing[m.id]" @click="runTest(m)">
                    <span class="material-symbols-outlined text-[18px]" :class="testing[m.id] ? 'animate-spin' : ''">{{ testing[m.id] ? 'progress_activity' : 'wifi_tethering' }}</span>
                  </button>
                  <button class="p-1.5 hover:text-primary transition-colors" title="编辑" @click="openEditModel(m)">
                    <span class="material-symbols-outlined text-[18px]">settings</span>
                  </button>
                  <button class="p-1.5 hover:text-error transition-colors" title="删除" @click="removeModel(m)">
                    <span class="material-symbols-outlined text-[18px]">delete</span>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Agent 任务映射 -->
    <section class="space-y-gutter">
      <div class="flex justify-between items-end">
        <h3 class="font-headline-md text-headline-md text-ink">Agent 任务映射</h3>
        <span class="font-mono text-label-mono text-outline">为特定任务定制处理模型与提示词</span>
      </div>

      <div class="space-y-4">
        <div
          v-for="t in tasks"
          :key="t.task_key"
          class="border border-border-subtle bg-white shadow-sm p-6"
          :class="t.is_implemented ? '' : 'opacity-80'"
        >
          <div class="flex items-center justify-between gap-8 flex-wrap">
            <!-- 左:任务信息 -->
            <div class="flex items-center gap-4 min-w-[260px]">
              <div class="w-10 h-10 bg-gray-50 border border-border-subtle flex items-center justify-center text-primary shrink-0">
                <span class="material-symbols-outlined">{{ TASK_META[t.task_key]?.icon || 'bolt' }}</span>
              </div>
              <div>
                <h4 class="font-body-md font-semibold text-ink flex items-center gap-2">
                  {{ TASK_META[t.task_key]?.label || t.task_key }}
                  <span v-if="!t.is_implemented" class="px-1.5 py-0.5 bg-gray-100 text-outline text-[10px] font-mono rounded">未启用</span>
                </h4>
                <p class="font-body-sm text-outline">{{ TASK_META[t.task_key]?.desc }}</p>
              </div>
            </div>
            <!-- 右:模型映射 + 编辑提示词 -->
            <div class="flex items-center gap-6 ml-auto">
              <div class="flex items-center gap-3">
                <span class="font-label-caps text-label-caps text-outline">映射模型</span>
                <select
                  class="bg-gray-50 border border-border-subtle px-3 py-1.5 font-mono text-label-mono text-ink focus:border-primary outline-none cursor-pointer min-w-[160px]"
                  :value="t.model_id ?? ''"
                  @change="changeTaskModel(t, $event)"
                >
                  <option value="" disabled>未指定</option>
                  <option v-for="m in activeModels" :key="m.id" :value="m.id">{{ m.name }}</option>
                </select>
              </div>
              <button
                class="flex items-center gap-1 text-primary font-label-caps text-label-caps hover:underline"
                @click="editorOpen[t.task_key] = !editorOpen[t.task_key]"
              >
                编辑提示词
                <span class="material-symbols-outlined text-[16px]">{{ editorOpen[t.task_key] ? 'expand_less' : 'expand_more' }}</span>
              </button>
            </div>
          </div>

          <!-- 折叠提示词编辑器 -->
          <div v-if="editorOpen[t.task_key]" class="mt-6 pt-6 border-t border-border-subtle space-y-3">
            <div class="flex justify-between items-center">
              <label class="font-label-caps text-label-caps text-outline">
                系统提示词 (System Prompt)
                <span v-if="!t.system_prompt" class="text-gray-neutral normal-case tracking-normal">· 当前用默认</span>
              </label>
              <div class="flex items-center gap-3">
                <button class="text-outline font-mono text-label-mono hover:text-ink" @click="resetPrompt(t)">恢复默认</button>
                <button
                  class="text-secondary-container font-mono text-label-mono flex items-center gap-1 disabled:opacity-40"
                  :disabled="!promptDirty(t) || savingTask[t.task_key]"
                  @click="savePrompt(t)"
                >
                  <span class="material-symbols-outlined text-[14px]">save</span>
                  {{ savingTask[t.task_key] ? '保存中…' : '保存' }}
                </button>
              </div>
            </div>
            <textarea
              v-model="promptDraft[t.task_key]"
              spellcheck="false"
              class="w-full h-56 p-4 font-mono text-label-mono leading-relaxed bg-gray-50 border border-border-subtle focus:border-primary outline-none resize-y"
              :placeholder="t.default_system_prompt"
            ></textarea>
            <p class="font-mono text-[11px] text-gray-neutral">留空保存即恢复默认提示词。占位文本为当前默认值。</p>
          </div>
        </div>
      </div>
    </section>

    <!-- 底部提示 -->
    <div class="relative h-28 w-full border-2 border-dashed border-border-subtle flex items-center justify-center bg-white overflow-hidden">
      <div class="absolute inset-0 opacity-[0.04]" style="background-image: radial-gradient(#2563eb 1px, transparent 1px); background-size: 24px 24px"></div>
      <div class="relative flex flex-col items-center gap-1 text-outline">
        <span class="material-symbols-outlined">info</span>
        <p class="font-body-sm">配置将实时生效于所有活跃的测试分析流程</p>
      </div>
    </div>

    <!-- 模型弹窗 -->
    <div v-if="modelModal.open" class="fixed inset-0 z-[70] flex items-center justify-center bg-black/30 p-4" @click.self="modelModal.open = false">
      <div class="bg-white w-full max-w-lg shadow-2xl border border-border-subtle">
        <div class="px-6 py-4 border-b border-border-subtle flex justify-between items-center">
          <h3 class="font-headline-md text-headline-md text-ink">{{ modelModal.id ? '编辑模型' : '添加模型' }}</h3>
          <button class="text-outline hover:text-ink" @click="modelModal.open = false"><span class="material-symbols-outlined">close</span></button>
        </div>
        <div class="p-6 space-y-4 max-h-[72vh] overflow-y-auto">
          <!-- 接入点 -->
          <div>
            <label class="font-label-caps text-label-caps text-outline block mb-1.5">接入点</label>
            <div v-if="!modelModal.id" class="flex gap-2 mb-2">
              <button
                class="px-3 py-1.5 border text-label-caps font-label-caps transition disabled:opacity-40"
                :class="modelModal.providerMode === 'existing' ? 'border-primary text-primary bg-primary/5' : 'border-border-subtle text-outline hover:bg-gray-50'"
                :disabled="!providers.length"
                @click="setProviderMode('existing')"
              >选择已有</button>
              <button
                class="px-3 py-1.5 border text-label-caps font-label-caps transition"
                :class="modelModal.providerMode === 'new' ? 'border-primary text-primary bg-primary/5' : 'border-border-subtle text-outline hover:bg-gray-50'"
                @click="setProviderMode('new')"
              >+ 新建接入点</button>
            </div>

            <select
              v-if="modelModal.providerMode === 'existing'"
              v-model.number="modelModal.provider_id"
              class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white"
              @change="resetTest"
            >
              <option v-if="!providers.length" :value="null" disabled>暂无接入点,请「新建接入点」</option>
              <option v-for="p in providers" :key="p.id" :value="p.id">{{ p.name }} · {{ p.base_url }}</option>
            </select>

            <div v-else class="space-y-3 border border-border-subtle p-3 bg-gray-50">
              <div>
                <label class="font-label-caps text-label-caps text-outline block mb-1.5">厂商</label>
                <select
                  v-model="modelModal.vendorKey"
                  class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white"
                  @change="onVendorChange"
                >
                  <option v-for="v in VENDOR_PRESETS" :key="v.key" :value="v.key">{{ v.label }}</option>
                </select>
              </div>
              <div>
                <label class="font-label-caps text-label-caps text-outline block mb-1.5">Base URL</label>
                <input v-model="modelModal.baseUrl" class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white font-mono text-label-mono" placeholder="https://api.openai.com/v1" @input="resetTest" />
              </div>
              <div>
                <label class="font-label-caps text-label-caps text-outline block mb-1.5">API Key</label>
                <input v-model="modelModal.apiKey" class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white font-mono text-label-mono" placeholder="sk-..." @input="resetTest" />
              </div>
            </div>
          </div>

          <!-- 模型名称(手填,datalist 仅作建议) -->
          <div>
            <label class="font-label-caps text-label-caps text-outline block mb-1.5">模型名称(发给 API 的 model)</label>
            <input
              v-model="modelModal.model_name"
              list="model-suggestions"
              class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none font-mono text-label-mono"
              placeholder="如 gpt-4o / deepseek-chat / GLM-5.1"
              @input="resetTest"
            />
            <datalist id="model-suggestions">
              <option v-for="s in modelSuggestions" :key="s" :value="s" />
            </datalist>
          </div>

          <!-- 展示名(可选) -->
          <div>
            <label class="font-label-caps text-label-caps text-outline block mb-1.5">展示名(可选,留空取模型名)</label>
            <input v-model="modelModal.name" class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none" :placeholder="modelModal.model_name || '如 GPT-4o'" />
          </div>

          <!-- 测试配置是否生效 -->
          <div class="flex items-center gap-3 pt-1">
            <button
              class="px-4 py-2 border border-border-subtle font-label-caps text-label-caps text-outline hover:bg-gray-50 transition flex items-center gap-1 disabled:opacity-40"
              :disabled="modelModal.testing"
              @click="runConfigTest"
            >
              <span class="material-symbols-outlined text-[16px]" :class="modelModal.testing ? 'animate-spin' : ''">{{ modelModal.testing ? 'progress_activity' : 'wifi_tethering' }}</span>
              {{ modelModal.testing ? '测试中…' : '测试配置' }}
            </button>
            <span
              v-if="modelModal.testMsg"
              class="font-mono text-label-mono truncate"
              :class="modelModal.testOk === true ? 'text-success' : modelModal.testOk === false ? 'text-error' : 'text-outline'"
              :title="modelModal.testMsg"
            >
              <span v-if="modelModal.testOk !== null" class="mr-1">{{ modelModal.testOk ? '✓' : '✗' }}</span>{{ modelModal.testMsg }}
            </span>
          </div>
        </div>
        <div class="px-6 py-4 border-t border-border-subtle flex justify-end gap-3">
          <button class="px-5 py-2 border border-border-subtle font-label-caps text-label-caps hover:bg-gray-50" @click="modelModal.open = false">取消</button>
          <button class="px-5 py-2 bg-primary text-on-primary font-label-caps text-label-caps hover:shadow-lg active:scale-95 disabled:opacity-40" :disabled="modelModal.busy" @click="submitModel">
            {{ modelModal.busy ? '保存中…' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 服务商管理弹窗 -->
    <div v-if="providerModal.open" class="fixed inset-0 z-[70] flex items-center justify-center bg-black/30 p-4" @click.self="providerModal.open = false">
      <div class="bg-white w-full max-w-2xl shadow-2xl border border-border-subtle max-h-[85vh] flex flex-col">
        <div class="px-6 py-4 border-b border-border-subtle flex justify-between items-center">
          <h3 class="font-headline-md text-headline-md text-ink">管理服务商</h3>
          <button class="text-outline hover:text-ink" @click="providerModal.open = false"><span class="material-symbols-outlined">close</span></button>
        </div>
        <div class="p-6 space-y-6 overflow-y-auto">
          <!-- 已有服务商 -->
          <div v-if="providers.length" class="border border-border-subtle divide-y divide-border-subtle">
            <div v-for="p in providers" :key="p.id" class="flex items-center justify-between px-4 py-3">
              <div class="min-w-0">
                <p class="font-body-md text-ink font-medium">{{ p.name }}</p>
                <p class="font-mono text-label-mono text-outline truncate">{{ p.base_url }} · key {{ p.api_key_masked || '未设置' }}</p>
              </div>
              <div class="flex items-center gap-1 text-outline shrink-0">
                <button class="p-1.5 hover:text-primary" title="编辑" @click="editProvider(p)"><span class="material-symbols-outlined text-[18px]">edit</span></button>
                <button class="p-1.5 hover:text-error" title="删除" @click="removeProvider(p)"><span class="material-symbols-outlined text-[18px]">delete</span></button>
              </div>
            </div>
          </div>

          <!-- 新增/编辑表单 -->
          <div class="space-y-3 border border-border-subtle p-4 bg-gray-50">
            <p class="font-label-caps text-label-caps text-outline">{{ providerModal.id ? '编辑服务商' : '新增服务商' }}</p>
            <input v-model="providerModal.name" class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white" placeholder="名称,如 OpenAI / 公司网关" />
            <input v-model="providerModal.base_url" class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white font-mono text-label-mono" placeholder="Base URL,如 https://api.openai.com/v1" />
            <input v-model="providerModal.api_key" class="w-full h-10 px-3 border border-border-subtle focus:border-primary outline-none bg-white font-mono text-label-mono" placeholder="API Key(编辑时留掩码不变)" />
            <div class="flex justify-end gap-3">
              <button v-if="providerModal.id" class="px-4 py-2 border border-border-subtle font-label-caps text-label-caps hover:bg-white" @click="resetProviderForm">取消编辑</button>
              <button class="px-5 py-2 bg-primary text-on-primary font-label-caps text-label-caps hover:shadow-lg active:scale-95 disabled:opacity-40" :disabled="providerModal.busy" @click="submitProvider">
                {{ providerModal.busy ? '保存中…' : providerModal.id ? '更新' : '新增' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

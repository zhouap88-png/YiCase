// 厂商预设目录:供「添加模型」一键选厂商 → 自动填 base_url + 给出常见模型。
//
// 约定:这些厂商都通过各自的「OpenAI 兼容」端点接入(统一 OpenAI 协议,仅 base_url 不同),
// 所以同一套 llm_client(instructor.from_openai)即可覆盖。
//
// base_url / models 都是「起步建议」,均可在表单里手改;真实可用模型以弹窗里
// 「获取模型」(GET /v1/models)拉到的为准。要加新厂商,往下面数组里加一项即可。
// 端点核对来源:MiniMax platform.minimaxi.com、小米 platform.xiaomimimo.com(2026-06)。

export interface VendorPreset {
  key: string // 稳定标识,也用作 model.vendor 标签
  label: string // 展示名
  base_url: string // OpenAI 兼容 base_url;'' 表示需手填
  models: string[] // 常见 model id 建议(非权威,可手填/拉取)
}

export const VENDOR_PRESETS: VendorPreset[] = [
  {
    key: 'openai',
    label: 'OpenAI',
    base_url: 'https://api.openai.com/v1',
    models: ['gpt-4o', 'gpt-4o-mini', 'gpt-4.1', 'gpt-4.1-mini', 'o3-mini', 'o1'],
  },
  {
    key: 'minimax',
    label: 'MiniMax',
    base_url: 'https://api.minimaxi.com/v1', // 国际站:https://api.minimax.io/v1
    models: ['MiniMax-Text-01', 'abab6.5s-chat'],
  },
  {
    key: 'xiaomi',
    label: '小米 MiMo',
    base_url: 'https://api.xiaomimimo.com/v1',
    models: ['mimo-v2.5-pro', 'mimo-v2-pro', 'mimo-v2-flash', 'mimo-v2-omni'],
  },
  {
    key: 'deepseek',
    label: 'DeepSeek',
    base_url: 'https://api.deepseek.com/v1',
    models: ['deepseek-chat', 'deepseek-reasoner'],
  },
  {
    key: 'qwen',
    label: '通义千问 Qwen',
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    models: ['qwen-max', 'qwen-plus', 'qwen-turbo'],
  },
  {
    key: 'zhipu',
    label: '智谱 GLM',
    base_url: 'https://open.bigmodel.cn/api/paas/v4',
    models: ['glm-4-plus', 'glm-4-air', 'glm-4-flash'],
  },
  {
    key: 'moonshot',
    label: 'Moonshot / Kimi',
    base_url: 'https://api.moonshot.cn/v1',
    models: ['moonshot-v1-8k', 'moonshot-v1-32k', 'moonshot-v1-128k'],
  },
  {
    key: 'custom',
    label: '自定义 / 其他',
    base_url: '',
    models: [],
  },
]

export const CUSTOM_VENDOR_KEY = 'custom'

export function findVendorPreset(key: string): VendorPreset | undefined {
  return VENDOR_PRESETS.find((v) => v.key === key)
}

// 名称里带 '/v1' 之类的厂商展示用:从 base_url 反猜厂商 key(尽力)。
export function guessVendorByBaseUrl(baseUrl: string): string {
  const u = (baseUrl || '').toLowerCase()
  const hit = VENDOR_PRESETS.find((v) => v.base_url && u.startsWith(v.base_url.toLowerCase()))
  return hit?.key || CUSTOM_VENDOR_KEY
}

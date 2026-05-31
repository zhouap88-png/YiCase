import { apiClient } from './client'

// === 服务商 ===
export interface Provider {
  id: number
  name: string
  base_url: string
  api_key_masked: string
  is_active: boolean
  created_at: string
  updated_at: string
}
export interface ProviderCreate {
  name: string
  base_url: string
  api_key: string
  is_active?: boolean
}
export type ProviderUpdate = Partial<ProviderCreate>

// === 模型 ===
export interface AIModel {
  id: number
  provider_id: number
  name: string
  model_name: string
  vendor: string
  is_active: boolean
  test_status: string // connected / error / unknown
  test_message: string | null
  last_tested_at: string | null
  created_at: string
  updated_at: string
}
export interface ModelCreate {
  provider_id: number
  name: string
  model_name: string
  vendor?: string
  is_active?: boolean
}
export type ModelUpdate = Partial<ModelCreate>

export interface TestResult {
  model_id: number
  status: string
  message: string
  latency_ms: number | null
  tested_at: string
}

// === 任务配置 ===
export interface TaskConfig {
  id: number
  task_key: string
  model_id: number | null
  system_prompt: string | null
  default_system_prompt: string
  is_implemented: boolean
  created_at: string
  updated_at: string
}
export interface TaskConfigUpdate {
  model_id?: number
  system_prompt?: string
}

// === Providers ===
export async function listProviders(): Promise<Provider[]> {
  const { data } = await apiClient.get<Provider[]>('/ai-config/providers')
  return data
}
export async function createProvider(payload: ProviderCreate): Promise<Provider> {
  const { data } = await apiClient.post<Provider>('/ai-config/providers', payload)
  return data
}
export async function updateProvider(id: number, payload: ProviderUpdate): Promise<Provider> {
  const { data } = await apiClient.put<Provider>(`/ai-config/providers/${id}`, payload)
  return data
}
export async function deleteProvider(id: number): Promise<void> {
  await apiClient.delete(`/ai-config/providers/${id}`)
}

// === Models ===
export async function listModels(): Promise<AIModel[]> {
  const { data } = await apiClient.get<AIModel[]>('/ai-config/models')
  return data
}
export async function createModel(payload: ModelCreate): Promise<AIModel> {
  const { data } = await apiClient.post<AIModel>('/ai-config/models', payload)
  return data
}
export async function updateModel(id: number, payload: ModelUpdate): Promise<AIModel> {
  const { data } = await apiClient.put<AIModel>(`/ai-config/models/${id}`, payload)
  return data
}
export async function deleteModel(id: number): Promise<void> {
  await apiClient.delete(`/ai-config/models/${id}`)
}
export async function testModel(id: number): Promise<TestResult> {
  const { data } = await apiClient.post<TestResult>(`/ai-config/models/${id}/test`)
  return data
}

// === Tasks ===
export async function listTasks(): Promise<TaskConfig[]> {
  const { data } = await apiClient.get<TaskConfig[]>('/ai-config/tasks')
  return data
}
export async function updateTask(taskKey: string, payload: TaskConfigUpdate): Promise<TaskConfig> {
  const { data } = await apiClient.put<TaskConfig>(`/ai-config/tasks/${taskKey}`, payload)
  return data
}

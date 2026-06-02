import { apiClient } from './client'

export interface Job {
  id: number
  type: string
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'canceled'
  progress_current: number
  progress_total: number
  progress_message: string | null
  logs: string[]
  result: Record<string, unknown> | null
  error: string | null
  project_id: number | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

/** 入队后台生成 Job(测试点 + 用例),立即返回 job 供轮询。 */
export async function startSowGeneration(
  projectId: number,
  moduleIds: number[],
  stages?: string[],
): Promise<Job> {
  const { data } = await apiClient.post<Job>('/generation/jobs', {
    project_id: projectId,
    module_ids: moduleIds,
    stages,
  })
  return data
}

export async function getJob(jobId: number): Promise<Job> {
  const { data } = await apiClient.get<Job>(`/jobs/${jobId}`)
  return data
}

export async function cancelJob(jobId: number): Promise<Job> {
  const { data } = await apiClient.post<Job>(`/jobs/${jobId}/cancel`)
  return data
}

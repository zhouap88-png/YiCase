import { apiClient } from './client'

export interface Execution {
  id: number
  test_case_id: number
  executed_by: number
  executed_by_name: string | null
  result: string // passed / failed / blocked / skipped
  comment: string | null
  duration_seconds: number | null
  environment: string | null
  build_version: string | null
  executed_at: string
}

export interface ExecutionCreate {
  result: string
  comment?: string
  duration_seconds?: number
  environment?: string
  build_version?: string
}

export async function listExecutions(caseId: number): Promise<Execution[]> {
  const { data } = await apiClient.get<Execution[]>(`/test-cases/${caseId}/executions`)
  return data
}

export async function recordExecution(
  caseId: number,
  payload: ExecutionCreate,
): Promise<Execution> {
  const { data } = await apiClient.post<Execution>(`/test-cases/${caseId}/executions`, payload)
  return data
}

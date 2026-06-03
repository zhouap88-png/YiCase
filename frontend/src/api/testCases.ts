import { apiClient } from './client'

export interface TestCaseListItem {
  id: number
  code: string
  title: string
  priority: string  // P0 / P1 / P2 / P3
  status: string    // draft / under_review / approved / rejected
  automation: string  // manual / automated
  design_method: string | null
  review_comment: string | null
  module_id: number
  module_name: string
  latest_execution_result: string | null  // passed / failed / blocked / skipped / null
  latest_executed_at: string | null
  updated_at: string
}

export interface TestStep {
  step: number
  action: string
  expected: string
}

export interface TestCasePublic {
  id: number
  code: string
  title: string
  preconditions: string | null
  steps: TestStep[] | null
  expected_result: string | null
  priority: string
  design_method: string | null
  test_category: string | null
  status: string
  automation: string
  source: string
  test_point_id: number
  created_at: string
  updated_at: string
}

export interface ListFilters {
  module_id?: number
  status?: string
  priority?: string
  execution_result?: string  // passed / failed / blocked / skipped / not_executed
  limit?: number
  offset?: number
}

export async function listProjectTestCases(
  projectId: number,
  filters: ListFilters = {},
): Promise<TestCaseListItem[]> {
  const { data } = await apiClient.get<TestCaseListItem[]>(
    `/projects/${projectId}/test-cases`,
    { params: filters },
  )
  return data
}

export async function getTestCase(caseId: number): Promise<TestCasePublic> {
  const { data } = await apiClient.get<TestCasePublic>(`/test-cases/${caseId}`)
  return data
}

export async function updateTestCase(
  caseId: number,
  patch: Partial<TestCasePublic>,
): Promise<TestCasePublic> {
  const { data } = await apiClient.put<TestCasePublic>(`/test-cases/${caseId}`, patch)
  return data
}

export async function deleteTestCase(caseId: number): Promise<void> {
  await apiClient.delete(`/test-cases/${caseId}`)
}

export async function batchReview(
  ids: number[],
  status: 'approved' | 'rejected',
  reviewComment?: string,
): Promise<{ updated: number }> {
  const { data } = await apiClient.post('/test-cases/batch-review', {
    ids,
    status,
    review_comment: reviewComment || null,
  })
  return data
}

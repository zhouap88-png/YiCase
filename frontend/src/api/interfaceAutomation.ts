import { apiClient } from './client'

export interface InterfaceSpec {
  id: number
  project_id: number
  filename: string
  spec_version: string
  title: string
  base_url: string | null
  uploaded_by: number
  created_at: string
}

export interface ApiEndpointListItem {
  id: number
  spec_id: number
  method: string
  path: string
  summary: string | null
  tags: string[] | null
}

export interface ApiEndpointDetail extends ApiEndpointListItem {
  project_id: number
  description: string | null
  parameters: { name: string; in: string; required: boolean; type: string; description?: string }[] | null
  request_body: { required?: boolean; content_type?: string; schema?: Record<string, unknown> } | null
  responses: Record<string, { description: string; schema?: Record<string, unknown> }> | null
  created_at: string
}

export interface SwaggerUploadResponse {
  spec: InterfaceSpec
  endpoints_count: number
  endpoints: ApiEndpointDetail[]
}

export async function uploadSwagger(projectId: number, file: File): Promise<SwaggerUploadResponse> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await apiClient.post<SwaggerUploadResponse>(
    `/projects/${projectId}/swagger`,
    form,
  )
  return data
}

export async function listSpecs(projectId: number): Promise<InterfaceSpec[]> {
  const { data } = await apiClient.get<InterfaceSpec[]>(`/projects/${projectId}/specs`)
  return data
}

export async function listEndpoints(
  projectId: number,
  params?: { spec_id?: number; method?: string; tag?: string },
): Promise<ApiEndpointListItem[]> {
  const { data } = await apiClient.get<ApiEndpointListItem[]>(
    `/projects/${projectId}/endpoints`,
    { params },
  )
  return data
}

export async function deleteSpec(specId: number): Promise<void> {
  await apiClient.delete(`/specs/${specId}`)
}

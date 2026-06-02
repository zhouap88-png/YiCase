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

// === M2: 端点↔需求点匹配 ===

export interface EndpointMatchDetail {
  id: number
  endpoint_id: number
  endpoint_method: string
  endpoint_path: string
  endpoint_summary: string | null
  requirement_point_id: number
  requirement_point_code: string
  requirement_point_title: string
  confidence: number
  match_source: string
}

export interface EndpointMatchPublic {
  id: number
  endpoint_id: number
  requirement_point_id: number
  project_id: number
  confidence: number
  match_source: string
  created_at: string
}

export async function autoMatch(projectId: number): Promise<EndpointMatchPublic[]> {
  const { data } = await apiClient.post<EndpointMatchPublic[]>(
    `/projects/${projectId}/endpoint-matches/auto`,
  )
  return data
}

export async function listMatches(
  projectId: number,
  params?: { endpoint_id?: number; requirement_point_id?: number },
): Promise<EndpointMatchDetail[]> {
  const { data } = await apiClient.get<EndpointMatchDetail[]>(
    `/projects/${projectId}/endpoint-matches`,
    { params },
  )
  return data
}

export async function createMatch(
  projectId: number,
  endpointId: number,
  requirementPointId: number,
): Promise<EndpointMatchPublic> {
  const { data } = await apiClient.post<EndpointMatchPublic>(
    `/projects/${projectId}/endpoint-matches`,
    { endpoint_id: endpointId, requirement_point_id: requirementPointId },
  )
  return data
}

export async function deleteMatch(matchId: number): Promise<void> {
  await apiClient.delete(`/endpoint-matches/${matchId}`)
}

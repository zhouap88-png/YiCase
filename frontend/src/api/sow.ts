import { apiClient } from './client'

export interface SOWFile {
  id: number
  project_id: number
  filename: string
  file_size: number
  mime_type: string
  parse_status: string // pending / parsing / parsed / failed
  parse_error: string | null
  uploaded_at: string
  parsed_at: string | null
}

export interface ChapterPoint {
  content: string
  priority: string
  order_index: number
}

export interface Chapter {
  chapter_index: string
  name: string
  points: ChapterPoint[]
}

export interface ParseChaptersResponse {
  file_id: number
  total_points: number
  chapters: Chapter[]
}

export interface ConfirmedChapter {
  module_id: number
  name: string
  point_count: number
}

export interface GenerationResult {
  module_id: number
  module_name: string
  test_points_created?: number
  test_cases_created?: number
  requirement_points_processed?: number
  test_points_processed?: number
  errors: unknown[]
}

export async function uploadFile(projectId: number, file: File): Promise<SOWFile> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await apiClient.post<SOWFile>(`/projects/${projectId}/files`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function parseChapters(fileId: number): Promise<ParseChaptersResponse> {
  const { data } = await apiClient.post<ParseChaptersResponse>(`/files/${fileId}/parse-chapters`)
  return data
}

export async function confirmChapters(
  fileId: number,
  chapters: Chapter[],
): Promise<ConfirmedChapter[]> {
  const { data } = await apiClient.post<ConfirmedChapter[]>(
    `/files/${fileId}/confirm-chapters`,
    chapters,
  )
  return data
}

export async function generateTestPoints(moduleId: number): Promise<GenerationResult> {
  const { data } = await apiClient.post<GenerationResult>(`/modules/${moduleId}/generate-test-points`)
  return data
}

export async function generateTestCases(moduleId: number): Promise<GenerationResult> {
  const { data } = await apiClient.post<GenerationResult>(`/modules/${moduleId}/generate-test-cases`)
  return data
}

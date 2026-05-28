import { apiClient, setToken } from './client'

export interface User {
  id: number
  username: string
  email: string | null
  full_name: string | null
  is_active: boolean
}

export interface RegisterPayload {
  username: string
  password: string
  email?: string
  full_name?: string
}

export async function login(username: string, password: string): Promise<void> {
  // 后端用 OAuth2PasswordRequestForm,要 application/x-www-form-urlencoded
  const form = new URLSearchParams()
  form.set('username', username)
  form.set('password', password)
  const { data } = await apiClient.post<{ access_token: string; token_type: string }>(
    '/auth/login',
    form,
  )
  setToken(data.access_token)
}

export async function register(payload: RegisterPayload): Promise<User> {
  const { data } = await apiClient.post<User>('/auth/register', payload)
  return data
}

export async function fetchMe(): Promise<User> {
  const { data } = await apiClient.get<User>('/auth/me')
  return data
}

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import * as authApi from '@/api/auth'
import { clearToken, getToken } from '@/api/client'
import type { User } from '@/api/auth'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(getToken())
  const user = ref<User | null>(null)
  const isAuthenticated = computed(() => !!token.value)

  async function login(username: string, password: string): Promise<void> {
    await authApi.login(username, password)
    token.value = getToken()
    await fetchMe()
  }

  async function fetchMe(): Promise<User> {
    const me = await authApi.fetchMe()
    user.value = me
    return me
  }

  function logout(): void {
    clearToken()
    token.value = null
    user.value = null
  }

  return { token, user, isAuthenticated, login, fetchMe, logout }
})

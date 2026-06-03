import { createRouter, createWebHistory } from 'vue-router'
import { getToken, setToken } from '@/api/client'
import { apiClient } from '@/api/client'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/Login.vue'),
      meta: { public: true },
    },
    {
      path: '/demo',
      name: 'demo',
      meta: { public: true },
      component: () => import('@/views/Login.vue'), // 临时组件,不会实际渲染
      beforeEnter: async () => {
        try {
          const { data } = await apiClient.post('/auth/demo-login')
          setToken(data.access_token)
          const { data: projects } = await apiClient.get('/projects')
          if (projects.length > 0) {
            return { name: 'workbench', params: { projectId: projects[0].id } }
          }
          return { name: 'dashboard' }
        } catch {
          return { name: 'login' }
        }
      },
    },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/Dashboard.vue'),
        },
        {
          path: 'projects/:projectId/cases',
          name: 'workbench',
          component: () => import('@/views/Workbench.vue'),
          props: true,
        },
        {
          path: 'sow/upload',
          name: 'sow-upload',
          component: () => import('@/views/SOWWizard.vue'),
        },
        {
          path: 'ai-settings',
          name: 'ai-settings',
          component: () => import('@/views/AISettings.vue'),
        },
      ],
    },
    {
      path: '/:catchAll(.*)',
      redirect: '/',
    },
  ],
})

router.beforeEach((to) => {
  if (!to.meta.public && !getToken()) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
})

export default router

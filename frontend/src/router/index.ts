import { createRouter, createWebHistory } from 'vue-router'
import { getToken } from '@/api/client'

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

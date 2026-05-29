import { ref } from 'vue'

export interface Crumb {
  label: string
  to?: string
}

/**
 * 顶栏面包屑/标题。页面可设置,MainLayout 渲染。
 * 为空时 MainLayout 回退到按路由名显示默认标题。
 */
export const headerCrumbs = ref<Crumb[]>([])

export function setHeaderCrumbs(crumbs: Crumb[]): void {
  headerCrumbs.value = crumbs
}

export function clearHeaderCrumbs(): void {
  headerCrumbs.value = []
}

import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import AgentsView from '../views/AgentsView.vue'
import SetupView from '../views/SetupView.vue'
import RoomView from '../views/RoomView.vue'
import ReportView from '../views/ReportView.vue'
import HistoryView from '../views/HistoryView.vue'
import IntelView from '../views/IntelView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView, meta: { title: '首页' } },
    { path: '/agents', name: 'agents', component: AgentsView, meta: { title: 'Agent 团队' } },
    { path: '/setup', name: 'setup', component: SetupView, meta: { title: '面试配置' } },
    { path: '/room/:id', name: 'room', component: RoomView, meta: { title: '模拟面试间', bare: true } },
    { path: '/report/:id', name: 'report', component: ReportView, meta: { title: '复盘报告' } },
    { path: '/history', name: 'history', component: HistoryView, meta: { title: '历史记录' } },
    { path: '/intel', name: 'intel', component: IntelView, meta: { title: '公司情报' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior(to) {
    // 锚点定位（为 sticky 顶栏预留偏移），其余页面回到顶部
    if (to.hash) return { el: to.hash, top: 88 }
    return { top: 0 }
  },
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · AI 模拟面试` : 'AI 模拟面试'
})

export default router

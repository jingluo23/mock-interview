import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 前后端分离：/api 代理到 FastAPI（127.0.0.1:8000），SSE 请求禁用缓冲
export default defineConfig({
  plugins: [vue()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})

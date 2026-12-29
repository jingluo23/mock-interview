/**
 * 面试官语音朗读器（模块级单例，room store 与气泡组件共用）：
 * - speak(text, persona, id)：合成 + 播放；新朗读打断旧播放（面试官说新话即压过旧话）；
 * - enabled 开关持久化 localStorage；同一消息 id 命中缓存不重复合成；
 * - 失败静默降级为纯文字（console 记录），不弹窗打断面试。
 */
import { ref } from 'vue'
import { api } from '../api/http.js'

const STORAGE_KEY = 'mock-interview:voice-read'
const CACHE_LIMIT = 12 // 缓存最近 12 条音频，防内存膨胀

export const readEnabled = ref(localStorage.getItem(STORAGE_KEY) !== 'off')
export const playingId = ref(null) // 正在朗读的消息 id（气泡图标动画用）
export const loadingId = ref(null) // 正在合成的消息 id

let current = null // { id, audio, url }
const cache = new Map() // id -> { url, persona }

function revokeCurrent() {
  playingId.value = null
  if (current) {
    current.audio.pause()
    current = null
  }
}

export function setReadEnabled(v) {
  readEnabled.value = v
  localStorage.setItem(STORAGE_KEY, v ? 'on' : 'off')
  if (!v) revokeCurrent()
}

/** 手动点播：正在播则停止（切换语义），否则合成播放（无视 enabled 开关） */
export async function replay(message, personaKey) {
  const id = String(message.id)
  if (playingId.value === id) {
    revokeCurrent()
    return
  }
  await speak(message.content, personaKey, id, { force: true })
}

/**
 * 朗读一段面试官话语。
 * @param {string} text 文本
 * @param {string} personaKey hr / tech / director
 * @param {string} id 消息 id（缓存与播放态标识）
 * @param {{force?:boolean}} opts force=true 跳过 enabled 开关（手动点播）
 */
export async function speak(text, personaKey, id, opts = {}) {
  const key = String(id)
  const clipped = String(text || '').trim().slice(0, 2000) // 后端 TTSRequest 上限
  if (!clipped) return
  if (!opts.force && !readEnabled.value) return
  revokeCurrent() // 新朗读打断旧播放

  let hit = cache.get(key)
  if (hit && hit.persona === personaKey) {
    play(hit, key)
    return
  }
  loadingId.value = key
  try {
    const blob = await api.synthesizeSpeech(clipped, personaKey)
    const url = URL.createObjectURL(blob)
    if (cache.has(key)) URL.revokeObjectURL(cache.get(key).url)
    cache.set(key, { url, persona: personaKey })
    if (cache.size > CACHE_LIMIT) {
      const oldest = cache.keys().next().value
      URL.revokeObjectURL(cache.get(oldest).url)
      cache.delete(oldest)
    }
    if (loadingId.value === key) {
      loadingId.value = null
      // 等待期间用户关掉了开关：已合成的音频不播
      if (opts.force || readEnabled.value) play(cache.get(key), key)
    }
  } catch (e) {
    if (loadingId.value === key) loadingId.value = null
    console.warn('[tts]', e?.message || e)
  }
}

function play(entry, id) {
  const audio = new Audio(entry.url)
  current = { id, audio }
  playingId.value = id
  audio.onended = () => {
    if (playingId.value === id) playingId.value = null
    if (current?.id === id) current = null
  }
  audio.onerror = () => {
    if (playingId.value === id) playingId.value = null
    if (current?.id === id) current = null
  }
  audio.play().catch(() => {
    // 自动播放策略拦截（极少见，用户已有交互）只清状态
    if (playingId.value === id) playingId.value = null
    if (current?.id === id) current = null
  })
}

/** 离开面试间时调用：停播并释放缓存 */
export function disposeSpeech() {
  revokeCurrent()
  loadingId.value = null
  for (const { url } of cache.values()) URL.revokeObjectURL(url)
  cache.clear()
}

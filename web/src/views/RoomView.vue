<script setup>
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  Send,
  PanelRight,
  X,
  LogOut,
  FileBarChart,
  Check,
  Loader2,
  CircleDashed,
  CircleAlert,
  FileSearch,
  Building2,
  Mic,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-vue-next'
import { useRoomStore } from '../stores/room.js'
import { api } from '../api/http.js'
import { PERSONAS, DIFFICULTIES } from '../constants/data.js'
import { useRecorder } from '../composables/useRecorder.js'
import { readEnabled, setReadEnabled } from '../composables/useSpeech.js'
import MessageBubble from '../components/MessageBubble.vue'
import RoundProgress from '../components/RoundProgress.vue'
import EvalPanel from '../components/EvalPanel.vue'
import RoundTransition from '../components/RoundTransition.vue'

const route = useRoute()
const router = useRouter()
const room = useRoomStore()

const sessionId = computed(() => String(route.params.id))
const notFound = ref(false)
const draft = ref('')
const showFinish = ref(false)
const panelOpen = ref(false)
const atBottom = ref(true)
const textareaRef = ref(null)
const messagesEl = ref(null)

const session = computed(() => room.session)
const stage = computed(() => room.stage)
const difficultyLabel = computed(
  () => DIFFICULTIES.find((d) => d.key === session.value?.difficulty)?.label || '标准'
)
const streamPersona = computed(() => PERSONAS[room.streamPersonaKey] || PERSONAS.hr)
const canSend = computed(
  () => stage.value === 'interviewing' && !room.streaming && draft.value.trim().length > 0
)

/* ---------- 语音输入：麦克风录音 → 后端转写 → 填入草稿 ---------- */
const recorder = useRecorder()
const transcribing = ref(false)
const voiceHint = ref('')
const canVoice = computed(() => stage.value === 'interviewing' && !room.streaming && !room.readonly)

watch(voiceHint, (v) => {
  if (v) setTimeout(() => (voiceHint.value = ''), 4000) // 提示 4s 自动消失
})

async function toggleMic() {
  if (transcribing.value) return
  if (recorder.recording.value) {
    const blob = recorder.stop()
    if (!blob || blob.size < 2000) {
      voiceHint.value = '录音太短，请长按说话后再停止'
      return
    }
    transcribing.value = true
    try {
      const text = await api.transcribeAudio(new File([blob], 'answer.wav', { type: 'audio/wav' }))
      draft.value = draft.value ? `${draft.value} ${text}` : text
      nextTick(() => textareaRef.value?.focus())
    } catch (e) {
      voiceHint.value = e?.message || '语音识别失败'
    } finally {
      transcribing.value = false
    }
  } else {
    voiceHint.value = ''
    await recorder.start()
    if (recorder.error.value) voiceHint.value = recorder.error.value
  }
}

onMounted(async () => {
  const ok = await room.init(sessionId.value)
  if (!ok) {
    notFound.value = true
    return
  }
  nextTick(scrollToBottom)
})

onBeforeUnmount(() => {
  recorder.cancel()
  room.dispose()
})

/* ---------- 滚动控制：贴底自动跟随，上翻则出现「回到底部」 ---------- */
function scrollToBottom() {
  const el = messagesEl.value
  if (el) el.scrollTop = el.scrollHeight
}
function onScroll() {
  const el = messagesEl.value
  if (!el) return
  atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 120
}
watch(
  () => [room.displayMessages.length, room.streamText],
  () => {
    if (atBottom.value) nextTick(scrollToBottom)
  }
)

/* ---------- 发送 ---------- */
async function sendText() {
  if (!canSend.value) return
  const text = draft.value.trim()
  draft.value = ''
  try {
    const res = await room.sendAnswer(text)
    if (res?.reportReady) router.push(`/report/${sessionId.value}`)
  } catch (e) {
    draft.value = text // 发送失败还原草稿
    console.error('[send failed]', e)
  }
}

function onKeydown(e) {
  // 中文输入法选词的 Enter 不发送
  if (e.isComposing || e.keyCode === 229) return
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendText()
  }
}

async function confirmFinish() {
  showFinish.value = false
  try {
    const res = await room.sendAnswer('（我选择提前结束本场面试，请生成复盘报告）', true)
    if (res?.reportReady) router.push(`/report/${sessionId.value}`)
  } catch (e) {
    console.error('[finish failed]', e)
  }
}

const prepDone = computed(() => session.value?.prepSteps?.filter((s) => s.status === 'done').length || 0)
</script>

<template>
  <!-- 会话不存在 -->
  <div v-if="notFound" class="flex flex-1 items-center justify-center p-4">
    <div class="card max-w-sm p-8 text-center">
      <p class="text-sm text-stone-500">会话不存在或已被删除</p>
      <router-link to="/history" class="btn-primary mt-4">返回历史记录</router-link>
    </div>
  </div>

  <div v-else-if="session" class="flex flex-1 flex-col overflow-hidden">
    <!-- ============ 沉浸式顶栏 ============ -->
    <header class="z-20 flex h-14 shrink-0 items-center gap-3 border-b border-stone-200 bg-white px-4">
      <button class="btn-ghost !px-2" aria-label="返回" @click="router.push('/history')">
        <ArrowLeft class="h-4 w-4" />
      </button>
      <div class="min-w-0">
        <p class="truncate text-sm font-semibold text-stone-900">
          {{ session.company }} · {{ session.position }}
        </p>
        <p class="text-[11px] text-stone-400">难度 · {{ difficultyLabel }}</p>
      </div>
      <div class="mx-auto hidden md:block">
        <RoundProgress :current="room.currentRound" :finished="stage === 'done'" />
      </div>
      <div class="ml-auto flex items-center gap-2 md:ml-0">
        <!-- 面试官语音朗读开关 -->
        <button
          v-if="stage === 'interviewing'"
          class="btn-ghost !px-2.5"
          :class="readEnabled ? '!text-brand-600' : '!text-stone-400'"
          :title="readEnabled ? '关闭面试官语音朗读' : '开启面试官语音朗读'"
          @click="setReadEnabled(!readEnabled)"
        >
          <Volume2 v-if="readEnabled" class="h-4 w-4" />
          <VolumeX v-else class="h-4 w-4" />
          <span class="hidden text-xs sm:inline">朗读</span>
        </button>
        <button
          v-if="stage === 'interviewing'"
          class="btn-secondary !border-red-200 !px-3 !py-1.5 !text-xs !text-red-500 hover:!border-red-300 hover:!text-red-600"
          @click="showFinish = true"
        >
          <LogOut class="h-3.5 w-3.5" />
          提前结束
        </button>
        <button class="btn-ghost !px-2 lg:hidden" aria-label="评估面板" @click="panelOpen = true">
          <PanelRight class="h-4 w-4" />
        </button>
      </div>
    </header>

    <!-- ============ 会前进度态 ============ -->
    <div v-if="stage === 'preparing'" class="flex flex-1 items-center justify-center overflow-y-auto p-4">
      <div class="card w-full max-w-md p-8">
        <p class="flex items-center gap-1.5 text-xs font-medium text-brand-600">
          <FileSearch class="h-4 w-4" />
          会前准备链 · A1 → A4
        </p>
        <h2 class="mt-3 text-xl font-bold text-stone-900">
          {{ session.company }} · {{ session.position }}
        </h2>
        <p class="mt-1 text-xs text-stone-400">四个 Agent 正在依次处理你的材料，完成后自动进入面试</p>

        <div class="mt-6 space-y-3">
          <div v-for="s in session.prepSteps" :key="s.key" class="flex items-start gap-3">
            <span class="mt-0.5">
              <Loader2 v-if="s.status === 'running'" class="h-4 w-4 animate-spin text-brand-500" />
              <span
                v-else-if="s.status === 'done'"
                class="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-500 text-white"
              >
                <Check class="h-2.5 w-2.5" />
              </span>
              <CircleAlert
                v-else-if="s.status === 'error'"
                class="h-4 w-4 text-red-400"
                :title="s.error"
              />
              <CircleDashed v-else class="h-4 w-4 text-stone-300" />
            </span>
            <div>
              <p
                class="text-sm font-medium"
                :class="s.status === 'pending' ? 'text-stone-400' : s.status === 'error' ? 'text-red-500' : 'text-stone-800'"
              >
                {{ s.label }}
              </p>
              <p class="text-[11px]" :class="s.status === 'error' ? 'text-red-400' : 'text-stone-400'">
                {{ s.status === 'error' ? s.error || '执行失败' : s.desc }}
              </p>
            </div>
          </div>
        </div>

        <div class="mt-6">
          <div class="mb-1.5 flex justify-between text-[11px] text-stone-400">
            <span>整体进度</span>
            <span class="tabular-nums">{{ prepDone }} / 4</span>
          </div>
          <div class="h-1.5 overflow-hidden rounded-full bg-stone-100">
            <div
              class="h-full rounded-full bg-brand-500 transition-all duration-500"
              :style="{ width: (prepDone / 4) * 100 + '%' }"
            />
          </div>
        </div>
        <p class="mt-4 text-[11px] leading-relaxed text-stone-400">
          现在离开也没关系：会话会保存在历史记录中，随时可以回来继续。
        </p>
      </div>
    </div>

    <!-- ============ 面试主体 ============ -->
    <div v-else class="flex flex-1 overflow-hidden">
      <!-- 消息区 -->
      <div class="flex min-w-0 flex-1 flex-col">
        <div ref="messagesEl" class="flex-1 overflow-y-auto px-4 py-5" @scroll="onScroll">
          <div class="mx-auto w-full max-w-3xl">
            <!-- 回放提示 -->
            <div
              v-if="room.readonly"
              class="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3"
            >
              <p class="flex items-center gap-2 text-xs text-amber-700">
                <FileBarChart class="h-4 w-4" />
                回放模式 · 本场面试已结束
              </p>
              <router-link
                v-if="session.report"
                :to="`/report/${session.id}`"
                class="btn-primary !px-3 !py-1.5 !text-xs"
              >
                查看复盘报告
              </router-link>
            </div>

            <!-- 历史消息回放（断线恢复） -->
            <MessageBubble v-for="m in room.displayMessages" :key="m.id" :message="m" />

            <!-- 流式打字机气泡 -->
            <div v-if="room.streaming" class="animate-fade-up my-3 flex gap-2.5">
              <img
                :src="streamPersona.avatar"
                :alt="streamPersona.name"
                class="h-9 w-9 shrink-0 rounded-full border border-stone-200 bg-brand-50 object-cover"
              />
              <div class="flex max-w-[80%] flex-col items-start gap-1">
                <span class="px-1 text-[11px] text-stone-400">{{ streamPersona.name }} 正在输入…</span>
                <div
                  class="rounded-2xl rounded-tl-sm border border-stone-200 bg-white px-4 py-2.5 text-sm leading-relaxed text-stone-800"
                >
                  <span class="whitespace-pre-line">{{ room.streamText }}</span
                  ><span class="ml-0.5 inline-block animate-caret text-brand-500">▌</span>
                </div>
              </div>
            </div>
            <div class="h-2" />
          </div>
        </div>

        <!-- 回到底部 -->
        <Transition
          enter-active-class="transition duration-200 ease-out"
          enter-from-class="opacity-0 translate-y-1"
          leave-active-class="transition duration-150 ease-in"
          leave-to-class="opacity-0 translate-y-1"
        >
          <button
            v-if="!atBottom"
            class="mx-auto -mt-14 mb-2 flex items-center gap-1 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs text-stone-500 shadow-card hover:text-stone-800"
            @click="scrollToBottom"
          >
            <ArrowLeft class="h-3 w-3 -rotate-90" />
            回到最新
          </button>
        </Transition>

        <!-- 输入区 -->
        <div class="shrink-0 border-t border-stone-200 bg-white px-4 py-3">
          <div class="mx-auto flex w-full max-w-3xl items-end gap-2">
            <!-- 语音输入：录音 → 停止转写 -->
            <button
              v-if="canVoice"
              class="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border transition-all duration-150 active:scale-95"
              :class="
                recorder.recording.value
                  ? 'border-red-300 bg-red-50 text-red-500'
                  : 'border-stone-300 bg-white text-stone-500 hover:border-brand-400 hover:text-brand-600'
              "
              :disabled="transcribing"
              :title="recorder.recording.value ? '停止录音并转写' : '语音输入'"
              :aria-label="'语音输入'"
              @click="toggleMic"
            >
              <Loader2 v-if="transcribing" class="h-5 w-5 animate-spin" />
              <Square v-else-if="recorder.recording.value" class="h-4 w-4 fill-current" />
              <Mic v-else class="h-5 w-5" />
            </button>
            <div class="flex flex-1 items-end rounded-2xl border border-stone-300 bg-white transition-all focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-200"
              :class="recorder.recording.value ? 'border-red-300 ring-2 ring-red-100' : ''"
            >
              <textarea
                ref="textareaRef"
                v-model="draft"
                :rows="Math.min(4, Math.max(1, draft.split('\n').length))"
                :disabled="room.readonly || room.streaming || recorder.recording.value"
                :placeholder="recorder.recording.value ? `录音中… ${recorder.seconds.value}s，点击左侧方块结束` : transcribing ? '语音转写中…' : room.readonly ? '回放模式，输入已停用' : room.streaming ? '面试官发言中…' : '输入回答…（Enter 发送，Shift+Enter 换行）'"
                class="max-h-32 min-h-[44px] flex-1 resize-none bg-transparent px-3.5 py-2.5 text-sm text-stone-800 placeholder-stone-400 outline-none disabled:cursor-not-allowed disabled:text-stone-400"
                @keydown="onKeydown"
              />
              <button
                class="m-1.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-all duration-150 active:scale-95"
                :class="canSend ? 'bg-brand-600 text-white hover:bg-brand-700' : 'cursor-not-allowed bg-stone-100 text-stone-300'"
                :disabled="!canSend"
                :aria-label="'发送'"
                @click="sendText"
              >
                <Send class="h-4 w-4" />
              </button>
            </div>
          </div>
          <p class="mx-auto mt-2 max-w-3xl text-[11px]" :class="voiceHint ? 'text-red-400' : 'text-stone-300'">
            {{
              voiceHint ||
              (recorder.recording.value
                ? '正在录音，说完点击方块结束，语音将转写为文字后发送'
                : 'Enter 发送 · 由 FastAPI + LangGraph 多 Agent 驱动')
            }}
          </p>
        </div>
      </div>

      <!-- 右侧评估面板（桌面） -->
      <aside class="hidden w-[340px] shrink-0 border-l border-stone-200 bg-white lg:block">
        <EvalPanel
          :session="session"
          :latest-eval="room.latestEval"
          :last-director="room.lastDirector"
          :current-round="room.currentRound"
        />
      </aside>
    </div>

    <!-- 移动端评估面板抽屉 -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        leave-active-class="transition duration-200 ease-in"
        leave-to-class="opacity-0"
      >
        <div v-if="panelOpen" class="fixed inset-0 z-40 lg:hidden" @click.self="panelOpen = false">
          <div class="absolute inset-0 bg-stone-900/25" />
          <div class="absolute inset-y-0 right-0 flex w-[86%] max-w-sm flex-col bg-white shadow-xl">
            <div class="flex h-12 shrink-0 items-center justify-between border-b border-stone-200 px-4">
              <span class="flex items-center gap-1.5 text-sm font-medium text-stone-700">
                <Building2 class="h-4 w-4 text-brand-500" />
                面试实况
              </span>
              <button class="btn-ghost !px-2" aria-label="关闭" @click="panelOpen = false">
                <X class="h-4 w-4" />
              </button>
            </div>
            <EvalPanel
              :session="session"
              :latest-eval="room.latestEval"
              :last-director="room.lastDirector"
              :current-round="room.currentRound"
            />
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- 提前结束确认 -->
    <Teleport to="body">
      <Transition
        enter-active-class="transition duration-200 ease-out"
        enter-from-class="opacity-0"
        leave-active-class="transition duration-150 ease-in"
        leave-to-class="opacity-0"
      >
        <div v-if="showFinish" class="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/35 p-4" @click.self="showFinish = false">
          <div class="card w-full max-w-sm animate-pop p-6">
            <h3 class="text-base font-bold text-stone-900">提前结束面试？</h3>
            <p class="mt-2 text-sm leading-relaxed text-stone-500">
              将基于已完成的回答生成复盘报告；未作答的题目不会纳入评分。
            </p>
            <div class="mt-5 flex justify-end gap-2">
              <button class="btn-secondary" @click="showFinish = false">再聊聊</button>
              <button
                class="inline-flex items-center gap-1.5 rounded-lg bg-red-500 px-5 py-2.5 text-sm font-medium text-white transition-all duration-150 hover:bg-red-600 active:scale-[0.98]"
                @click="confirmFinish"
              >
                <LogOut class="h-4 w-4" />
                确认结束
              </button>
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>

    <!-- 轮次切换过场 -->
    <RoundTransition :data="room.roundTransition" />
  </div>
</template>

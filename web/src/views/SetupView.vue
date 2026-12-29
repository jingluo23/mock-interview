<script setup>
import { reactive, ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Building2,
  Briefcase,
  Gauge,
  FileText,
  Upload,
  WandSparkles,
  ArrowLeft,
  ArrowRight,
  Check,
  CircleAlert,
  LoaderCircle,
} from 'lucide-vue-next'
import * as pdfjsLib from 'pdfjs-dist'
import PdfjsWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?worker'
import { useSessionStore } from '../stores/session.js'
import { api } from '../api/http.js'
import { DIFFICULTIES, DEMO_MATERIALS } from '../constants/data.js'

pdfjsLib.GlobalWorkerOptions.workerPort = new PdfjsWorker()

const route = useRoute()
const router = useRouter()
const sessionStore = useSessionStore()

const step = ref(1)
const STEPS = [
  { n: 1, label: '公司与岗位' },
  { n: 2, label: '职位描述 JD' },
  { n: 3, label: '个人简历' },
]

const form = reactive({
  company: '',
  position: '',
  difficulty: 'normal',
  jdText: '',
  resumeText: '',
})

const errors = reactive({ company: '', position: '', jdText: '', resumeText: '' })

/* 「再来一次」：复用历史会话材料预填（详情接口取 jdText/resumeText）；「公司情报」页跳转：仅预填公司名 */
onMounted(async () => {
  await sessionStore.ensureLoaded()
  const retryId = route.query.retry
  if (retryId) {
    try {
      const s = await sessionStore.fetchDetail(String(retryId))
      if (s) {
        Object.assign(form, {
          company: s.company,
          position: s.position,
          difficulty: s.difficulty,
          jdText: s.jdText,
          resumeText: s.resumeText,
        })
        return
      }
    } catch {
      /* 会话可能已被删除，继续走公司名预填 */
    }
  }
  if (typeof route.query.company === 'string' && route.query.company.trim()) {
    form.company = route.query.company.trim()
  }
})

const jdLen = computed(() => form.jdText.trim().length)
const resumeLen = computed(() => form.resumeText.trim().length)

function lenCls(len, min = 200) {
  return len >= min ? 'text-emerald-600' : 'text-stone-400'
}

function validateStep(n) {
  errors.company = ''
  errors.position = ''
  errors.jdText = ''
  errors.resumeText = ''
  if (n === 1) {
    if (!form.company.trim()) errors.company = '请输入目标公司名称'
    if (!form.position.trim()) errors.position = '请输入目标岗位名称'
    return !errors.company && !errors.position
  }
  if (n === 2) {
    if (jdLen.value < 200) errors.jdText = `JD 至少 200 字（当前 ${jdLen.value} 字），过短的描述会导致题库质量下降`
    return !errors.jdText
  }
  if (resumeLen.value < 200) errors.resumeText = `简历至少 200 字（当前 ${resumeLen.value} 字）`
  return !errors.resumeText
}

function next() {
  if (step.value === 1 && !validateStep(1)) return
  if (step.value === 2 && !validateStep(2)) return
  if (step.value < 3) step.value += 1
}

const submitting = ref(false)
const submitError = ref('')
async function submit() {
  if (!validateStep(3) || submitting.value) return
  submitting.value = true
  submitError.value = ''
  try {
    const id = await sessionStore.createSession({
      company: form.company.trim(),
      position: form.position.trim(),
      difficulty: form.difficulty,
      jdText: form.jdText.trim(),
      resumeText: form.resumeText.trim(),
    })
    router.push(`/room/${id}`)
  } catch (e) {
    submitError.value = e?.message || '创建失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

/* ============ 文件上传：.txt / .md 直接读取；.pdf 提取文本层；图片走后端多模态大模型识别 ============ */
const UPLOAD_ACCEPT =
  '.txt,.md,.markdown,.pdf,.png,.jpg,.jpeg,.webp,.bmp,image/png,image/jpeg,image/webp'
const IMAGE_EXTS = ['.png', '.jpg', '.jpeg', '.webp', '.bmp']
const MAX_FILE_SIZE = 25 * 1024 * 1024

const upload = reactive({ busy: false, stage: '' })

const uploadLabel = computed(() => {
  if (!upload.busy) return '上传 .txt / .md / .pdf / 图片'
  if (upload.stage === 'image') return '大模型识别图片中…'
  return '解析 PDF 中…'
})

function cleanText(t) {
  return String(t || '')
    .replace(/\r\n?/g, '\n')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

function readAsText(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(cleanText(reader.result))
    reader.onerror = () => reject(new Error('文件读取失败'))
    reader.readAsText(file, 'utf-8')
  })
}

/* PDF：提取每页文本层；扫描件（无文本层）明确提示 */
async function extractPdf(file) {
  const data = await file.arrayBuffer()
  const doc = await pdfjsLib.getDocument({
    data,
    cMapUrl: `https://cdn.jsdelivr.net/npm/pdfjs-dist@${pdfjsLib.version}/cmaps/`,
    cMapPacked: true,
    standardFontDataUrl: `https://cdn.jsdelivr.net/npm/pdfjs-dist@${pdfjsLib.version}/standard_fonts/`,
  }).promise
  const pages = []
  for (let i = 1; i <= doc.numPages; i++) {
    const page = await doc.getPage(i)
    const content = await page.getTextContent()
    pages.push(
      content.items
        .filter((it) => typeof it.str === 'string')
        .map((it) => it.str + (it.hasEOL ? '\n' : ''))
        .join('')
    )
  }
  const text = cleanText(pages.join('\n'))
  if (text.replace(/\s/g, '').length < 50) {
    throw new Error('该 PDF 无文本层（疑似扫描件），请直接粘贴简历文本')
  }
  return text
}

/* 图片简历/JD：上传后端，由 deepseek-v4-flash-vision-exp 多模态大模型直接识别为文本 */
async function recognizeImage(file, field) {
  const purpose = field === 'jdText' ? 'jd' : 'resume'
  const text = await api.ocrImage(file, purpose)
  if (!text || text.replace(/\s/g, '').length < 50) {
    throw new Error('图片中未识别出足够内容，请改用 PDF 或直接粘贴文本')
  }
  return cleanText(text)
}

function pickFile(field) {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = UPLOAD_ACCEPT
  input.style.display = 'none'
  document.body.appendChild(input)
  const cleanup = () => input.remove()
  input.oncancel = cleanup
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file || upload.busy) return cleanup()
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    upload.busy = true
    upload.stage = ''
    try {
      if (file.size > MAX_FILE_SIZE) throw new Error('文件过大（上限 25MB）')
      let text = ''
      if (file.type === 'application/pdf' || ext === '.pdf') {
        upload.stage = 'pdf'
        text = await extractPdf(file)
      } else if (file.type.startsWith('image/') || IMAGE_EXTS.includes(ext)) {
        upload.stage = 'image'
        text = await recognizeImage(file, field)
      } else {
        text = await readAsText(file)
      }
      form[field] = text
      errors[field] = ''
    } catch (e) {
      errors[field] = e?.message || '文件解析失败，请改用文本粘贴'
    } finally {
      upload.busy = false
      upload.stage = ''
      cleanup()
    }
  }
  input.click()
}

function fillDemo() {
  Object.assign(form, {
    company: DEMO_MATERIALS.company,
    position: DEMO_MATERIALS.position,
    difficulty: DEMO_MATERIALS.difficulty,
    jdText: DEMO_MATERIALS.jdText,
    resumeText: DEMO_MATERIALS.resumeText,
  })
  Object.keys(errors).forEach((k) => (errors[k] = ''))
}
</script>

<template>
  <div class="mx-auto w-full max-w-3xl flex-1 px-4 py-10">
    <div class="mb-8 flex items-end justify-between">
      <div>
        <h1 class="text-2xl font-bold text-stone-900">面试配置</h1>
        <p class="mt-1 text-sm text-stone-400">三份材料 + 一个难度，交给 10 个 AI 面试官</p>
      </div>
      <button class="btn-ghost text-brand-600 hover:bg-brand-50" @click="fillDemo">
        <WandSparkles class="h-4 w-4" />
        填入示例材料
      </button>
    </div>

    <!-- 步骤条 -->
    <div class="card mb-6 flex items-center justify-between px-6 py-4">
      <template v-for="(s, i) in STEPS" :key="s.n">
        <div class="flex items-center gap-2.5">
          <span
            class="flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold"
            :class="
              step > s.n
                ? 'bg-brand-600 text-white'
                : step === s.n
                  ? 'bg-brand-100 text-brand-700 ring-2 ring-brand-500'
                  : 'bg-stone-100 text-stone-400'
            "
          >
            <Check v-if="step > s.n" class="h-3.5 w-3.5" />
            <template v-else>{{ s.n }}</template>
          </span>
          <span class="text-sm" :class="step >= s.n ? 'font-medium text-stone-800' : 'text-stone-400'">
            {{ s.label }}
          </span>
        </div>
        <span v-if="i < STEPS.length - 1" class="h-px flex-1 mx-3" :class="step > s.n ? 'bg-brand-400' : 'bg-stone-200'" />
      </template>
    </div>

    <div class="card p-6 sm:p-8">
      <!-- ========= 第 1 步：公司与岗位 ========= -->
      <div v-if="step === 1" class="animate-fade-in space-y-5">
        <div>
          <label class="label-base" for="company">目标公司</label>
          <div class="relative">
            <Building2 class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
            <input
              id="company"
              v-model="form.company"
              class="input-base pl-9"
              placeholder="例如：示例科技"
              @input="errors.company = ''"
            />
          </div>
          <p v-if="errors.company" class="mt-1.5 flex items-center gap-1 text-xs text-red-500">
            <CircleAlert class="h-3.5 w-3.5" />{{ errors.company }}
          </p>
        </div>
        <div>
          <label class="label-base" for="position">目标岗位</label>
          <div class="relative">
            <Briefcase class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
            <input
              id="position"
              v-model="form.position"
              class="input-base pl-9"
              placeholder="例如：Agent 工程师"
              @input="errors.position = ''"
            />
          </div>
          <p v-if="errors.position" class="mt-1.5 flex items-center gap-1 text-xs text-red-500">
            <CircleAlert class="h-3.5 w-3.5" />{{ errors.position }}
          </p>
        </div>
        <div>
          <span class="label-base">面试难度</span>
          <div class="grid grid-cols-3 gap-3">
            <button
              v-for="d in DIFFICULTIES"
              :key="d.key"
              type="button"
              class="rounded-xl border p-3.5 text-left transition-all duration-150"
              :class="
                form.difficulty === d.key
                  ? 'border-brand-500 bg-brand-50 ring-2 ring-brand-200'
                  : 'border-stone-200 hover:border-brand-300'
              "
              @click="form.difficulty = d.key"
            >
              <span class="flex items-center gap-1.5 text-sm font-semibold text-stone-800">
                <Gauge class="h-4 w-4" :class="form.difficulty === d.key ? 'text-brand-600' : 'text-stone-400'" />
                {{ d.label }}
              </span>
              <span class="mt-1 block text-[11px] text-stone-400">{{ d.desc }}</span>
            </button>
          </div>
        </div>
      </div>

      <!-- ========= 第 2 / 3 步：JD 与简历 ========= -->
      <div v-else-if="step === 2 || step === 3" class="animate-fade-in">
        <div class="mb-3 flex items-center justify-between">
          <label class="label-base !mb-0" for="material">
            {{ step === 2 ? '职位描述（JD）全文' : '个人简历全文' }}
          </label>
          <button
            class="btn-ghost text-xs text-brand-600 hover:bg-brand-50"
            :disabled="upload.busy"
            :title="upload.busy ? '' : '支持 .txt / .md / .pdf 本地解析；图片由大模型识别'"
            @click="pickFile(step === 2 ? 'jdText' : 'resumeText')"
          >
            <LoaderCircle v-if="upload.busy" class="h-3.5 w-3.5 animate-spin" />
            <Upload v-else class="h-3.5 w-3.5" />
            {{ uploadLabel }}
          </button>
        </div>
        <textarea
          v-if="step === 2"
          id="material"
          v-model="form.jdText"
          rows="12"
          class="input-base resize-y font-mono text-[13px] leading-relaxed"
          placeholder="粘贴目标岗位的 JD 全文，包括职责与任职要求…"
          @input="errors.jdText = ''"
        />
        <textarea
          v-else
          id="material"
          v-model="form.resumeText"
          rows="12"
          class="input-base resize-y font-mono text-[13px] leading-relaxed"
          placeholder="粘贴简历全文（教育经历、工作经历、项目经验、技术栈）…"
          @input="errors.resumeText = ''"
        />
        <div class="mt-2 flex items-center justify-between">
          <p v-if="(step === 2 ? errors.jdText : errors.resumeText)" class="flex items-center gap-1 text-xs text-red-500">
            <CircleAlert class="h-3.5 w-3.5" />{{ step === 2 ? errors.jdText : errors.resumeText }}
          </p>
          <span v-else class="text-xs text-stone-300">材料仅用于生成本场题库，不会保留原始文件</span>
          <span class="ml-auto text-xs tabular-nums" :class="lenCls(step === 2 ? jdLen : resumeLen)">
            {{ step === 2 ? jdLen : resumeLen }} / 200 字
          </span>
        </div>
      </div>

      <!-- 底部操作 -->
      <div class="mt-8 flex items-center justify-between border-t border-stone-100 pt-5">
        <button v-if="step > 1" class="btn-secondary" @click="step -= 1">
          <ArrowLeft class="h-4 w-4" />
          上一步
        </button>
        <span v-else class="text-xs text-stone-300">Step {{ step }} / 3</span>
        <button v-if="step < 3" class="btn-primary" @click="next">
          下一步
          <ArrowRight class="h-4 w-4" />
        </button>
        <button v-else class="btn-primary" :disabled="submitting" @click="submit">
          <LoaderCircle v-if="submitting" class="h-4 w-4 animate-spin" />
          <FileText v-else class="h-4 w-4" />
          {{ submitting ? '正在创建…' : '开始面试' }}
        </button>
      </div>
      <p v-if="submitError" class="mt-3 flex items-center gap-1 text-xs text-red-500">
        <CircleAlert class="h-3.5 w-3.5" />{{ submitError }}
      </p>
    </div>
  </div>
</template>

/**
 * 语音输入录音器：WebAudio 采集麦克风 → 降采样 16kHz 单声道 → 16bit PCM WAV Blob。
 *
 * 输出格式与后端契约一致（paraformer: format=wav, sample_rate=16000），
 * 服务端零转码直传识别；浏览器不支持的场景（无 HTTPS/无麦克风）优雅报错。
 */
import { ref } from 'vue'

const TARGET_RATE = 16000
const MAX_SECONDS = 120 // 单段录音上限，防止误触长录

export function useRecorder() {
  const recording = ref(false)
  const seconds = ref(0) // 已录时长（秒）
  const error = ref('')

  let ctx = null
  let stream = null
  let node = null
  let source = null
  let chunks = []
  let timer = null
  let autoStop = null

  /** 线性插值降采样：Float32 @ ctx.sampleRate → Float32 @ 16kHz */
  function downsample(buffer, fromRate) {
    if (fromRate === TARGET_RATE) return buffer
    const ratio = fromRate / TARGET_RATE
    const outLen = Math.floor(buffer.length / ratio)
    const result = new Float32Array(outLen)
    for (let i = 0; i < outLen; i++) {
      const pos = i * ratio
      const idx = Math.floor(pos)
      const frac = pos - idx
      const a = buffer[idx] ?? 0
      const b = buffer[idx + 1] ?? a
      result[i] = a + (b - a) * frac
    }
    return result
  }

  /** Float32 mono → 44 字节头 + 16bit PCM 的 WAV Blob */
  function encodeWav(samples) {
    const buf = new ArrayBuffer(44 + samples.length * 2)
    const view = new DataView(buf)
    const writeStr = (offset, str) => {
      for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i))
    }
    writeStr(0, 'RIFF')
    view.setUint32(4, 36 + samples.length * 2, true)
    writeStr(8, 'WAVE')
    writeStr(12, 'fmt ')
    view.setUint32(16, 16, true) // fmt chunk size
    view.setUint16(20, 1, true) // PCM
    view.setUint16(22, 1, true) // mono
    view.setUint32(24, TARGET_RATE, true)
    view.setUint32(28, TARGET_RATE * 2, true) // byte rate
    view.setUint16(32, 2, true) // block align
    view.setUint16(34, 16, true) // bits per sample
    writeStr(36, 'data')
    view.setUint32(40, samples.length * 2, true)
    let offset = 44
    for (let i = 0; i < samples.length; i++, offset += 2) {
      const s = Math.max(-1, Math.min(1, samples[i]))
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    }
    return new Blob([view], { type: 'audio/wav' })
  }

  function cleanup() {
    if (timer) clearInterval(timer)
    if (autoStop) clearTimeout(autoStop)
    timer = autoStop = null
    if (node) node.disconnect()
    if (source) source.disconnect()
    if (ctx) ctx.close().catch(() => {})
    node = source = ctx = null
    if (stream) stream.getTracks().forEach((t) => t.stop())
    stream = null
  }

  async function start() {
    error.value = ''
    if (recording.value) return
    if (!navigator.mediaDevices?.getUserMedia) {
      error.value = '当前浏览器不支持录音（需 Chrome/Edge 且 HTTPS 或 localhost）'
      return
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true },
      })
    } catch {
      error.value = '无法访问麦克风，请检查浏览器授权'
      return
    }
    ctx = new (window.AudioContext || window.webkitAudioContext)()
    source = ctx.createMediaStreamSource(stream)
    // ScriptProcessor 虽已被标记废弃，但全浏览器可用且实现最简（短录音场景无性能压力）
    node = ctx.createScriptProcessor(4096, 1, 1)
    chunks = []
    node.onaudioprocess = (e) => {
      chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)))
    }
    source.connect(node)
    node.connect(ctx.destination)
    recording.value = true
    seconds.value = 0
    timer = setInterval(() => {
      seconds.value += 1
    }, 1000)
    autoStop = setTimeout(() => {
      if (recording.value) stop() // 达到时长上限自动收音
    }, MAX_SECONDS * 1000)
  }

  /** 停止并返回 WAV Blob（未开始或无数据时返回 null） */
  function stop() {
    if (!recording.value) return null
    recording.value = false
    const sampleRate = ctx ? ctx.sampleRate : 44100 // cleanup 会置空 ctx，先留存采样率
    const totalLen = chunks.reduce((a, c) => a + c.length, 0)
    const merged = new Float32Array(totalLen)
    let offset = 0
    for (const c of chunks) {
      merged.set(c, offset)
      offset += c.length
    }
    cleanup()
    if (!totalLen) return null
    return encodeWav(downsample(merged, sampleRate))
  }

  function cancel() {
    if (!recording.value) return
    recording.value = false
    cleanup()
  }

  return { recording, seconds, error, start, stop, cancel }
}

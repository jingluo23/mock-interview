/**
 * POST-SSE 客户端：fetch + ReadableStream 手动解析（EventSource 不支持 POST）。
 * 按空行分帧，解析 event:/data: 字段，交给 handlers[event] 分发；支持 abort。
 */
export async function postSSE(path, body, handlers = {}, signal) {
  const resp = await fetch('/api' + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!resp.ok || !resp.body) {
    let message = `连接失败（HTTP ${resp.status}）`
    try {
      const payload = await resp.json()
      if (payload?.message) message = payload.message
    } catch {
      /* ignore */
    }
    throw new Error(message)
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''

  const dispatch = (frame) => {
    let event = 'message'
    let data = ''
    for (const line of frame.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data += line.slice(5).trim()
    }
    if (!data) return
    let parsed
    try {
      parsed = JSON.parse(data)
    } catch {
      return
    }
    handlers[event]?.(parsed)
  }

  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let idx
    while ((idx = buf.indexOf('\n\n')) >= 0) {
      dispatch(buf.slice(0, idx))
      buf = buf.slice(idx + 2)
    }
  }
  if (buf.trim()) dispatch(buf)
}

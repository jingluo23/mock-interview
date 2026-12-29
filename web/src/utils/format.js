export function timeHM(iso) {
  const d = new Date(iso)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

export function fmtDate(iso) {
  const d = new Date(iso)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function fmtDateTime(iso) {
  return `${fmtDate(iso)} ${timeHM(iso)}`
}

/** 结论徽标 → 样式类（无紫色，纯色淡底） */
export const CONCLUSION_STYLE = {
  强推荐: 'bg-emerald-50 text-emerald-700 border border-emerald-200',
  推荐: 'bg-teal-50 text-teal-700 border border-teal-200',
  待定: 'bg-amber-50 text-amber-700 border border-amber-200',
  不建议: 'bg-red-50 text-red-600 border border-red-200',
}

export const STAGE_META = {
  preparing: { label: '会前准备中', cls: 'bg-stone-100 text-stone-600 border border-stone-200' },
  interviewing: { label: '面试进行中', cls: 'bg-teal-50 text-teal-700 border border-teal-200' },
  reviewing: { label: '复盘生成中', cls: 'bg-amber-50 text-amber-700 border border-amber-200' },
  done: { label: '已完成', cls: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
}

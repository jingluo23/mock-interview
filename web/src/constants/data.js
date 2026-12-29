/**
 * 前端静态展示常量：面试官人设、难度、十大 Agent 角色墙、会前进度步骤、情报维度与示例材料。
 * 运行时数据（会话/消息/评估/报告/题库）全部来自后端 API，本文件不包含任何模拟数据。
 */

/* ---------------- 三位面试官人设（轮次过场与消息气泡使用） ---------------- */
export const PERSONAS = {
  hr: {
    key: 'hr',
    round: 0,
    name: '王姐',
    title: 'HR 经理 · 初面',
    avatar: '/images/avatar-hr.png',
    persona: '亲和但敏锐的 HR：关注经历主线、离职原因与稳定性，口语化短句提问。',
    greeting: '你好呀，我是负责初面的王姐，咱们先轻松聊聊，不用紧张～',
  },
  tech: {
    key: 'tech',
    round: 1,
    name: '李工',
    title: '高级工程师 · 技术面',
    avatar: '/images/avatar-tech.png',
    persona: '务实的高级工程师：打破砂锅问到底，重视数据口径与线上经验。',
    greeting: '你好，我是技术面的李工。接下来我们聊点实在的，主要围绕你的项目和技术细节。',
  },
  director: {
    key: 'director',
    round: 2,
    name: '陈总',
    title: '技术总监 · 终面',
    avatar: '/images/avatar-director.png',
    persona: '视角升维的技术总监：关注架构权衡、业务视野与成长性。',
    greeting: '你好，我是技术总监老陈。前两轮辛苦了，最后我们聊些更宏观的话题。',
  },
}

export const ROUND_LABELS = ['HR 初面', '技术面', '总监终面']
export const ROUND_TYPES = ['hr', 'tech', 'director']
export const DIFFICULTIES = [
  { key: 'easy', label: '轻松', desc: '追问上限 1 次 · 节奏友好', probe: 1 },
  { key: 'normal', label: '标准', desc: '追问上限 2 次 · 贴近真实', probe: 2 },
  { key: 'hard', label: '高压', desc: '追问上限 3 次 · 压力面节奏', probe: 3 },
]

/* ---------------- 十大 Agent 角色墙（首页展示，icon 为 lucide 组件名；io 对应设计书 4.x 输入输出契约） ---------------- */
export const AGENT_WALL = [
  {
    code: 'resume_analyst',
    name: '简历深挖',
    stage: '会前',
    icon: 'FileSearch',
    duty: '把简历变成可考察的考点地图：亮点 / 疑点 / 深挖点',
    io: { input: '简历全文（PDF 由前端预解析为纯文本）', output: 'resume_insight 考点地图：亮点 / 疑点 / 深挖点 / 风险信号' },
  },
  {
    code: 'jd_analyst',
    name: '岗位画像',
    stage: '会前',
    icon: 'Target',
    duty: 'JD 提炼为结构化画像：硬技能权重、软素质、隐性考察信号',
    io: { input: '目标岗位 JD 文本', output: '结构化岗位画像：硬技能权重 / 软素质 / 隐性考察信号' },
  },
  {
    code: 'intel_researcher',
    name: '情报调研',
    stage: '会前',
    icon: 'Globe',
    duty: '联网采集公司业务、技术栈、近期动态与面试口碑，产出情报卡',
    io: { input: '公司名称（联网检索）', output: '公司情报卡：业务 / 技术栈 / 近期动态 / 面试口碑' },
  },
  {
    code: 'question_strategist',
    name: '出题官',
    stage: '会前',
    icon: 'ListChecks',
    duty: '融合简历洞察 + 岗位画像 + 情报卡，生成分轮题库与追问预案',
    io: { input: '简历洞察 + 岗位画像 + 情报卡', output: '分轮题库（每轮 5 题）+ 每题追问预案' },
  },
  {
    code: 'director',
    name: '面试导演',
    stage: '会中',
    icon: 'Clapperboard',
    duty: 'Supervisor 调度中枢：决定追问 / 换题 / 换轮 / 结束，控制节奏',
    io: { input: '答题实时状态 + 评估官评分流', output: '调度决策：追问 / 换题 / 换轮 / 结束' },
  },
  {
    code: 'hr_interviewer',
    name: 'HR 面试官',
    stage: '会中 · 轮 1',
    icon: 'UserRound',
    duty: '初面：自我介绍、经历概述、离职原因、动机与稳定性',
    io: { input: '轮 1 题库 + 追问预案', output: '初面提问：自我介绍 / 经历 / 离职原因 / 动机稳定性' },
  },
  {
    code: 'tech_interviewer',
    name: '技术面试官',
    stage: '会中 · 轮 2',
    icon: 'Code2',
    duty: '技术面：项目深挖、技术原理、线上问题、系统设计',
    io: { input: '轮 2 题库 + 追问预案', output: '技术面提问：项目深挖 / 原理 / 线上问题 / 系统设计' },
  },
  {
    code: 'director_interviewer',
    name: '总监面试官',
    stage: '会中 · 轮 3',
    icon: 'Building2',
    duty: '终面：架构视野、权衡决策、软素质、候选人反问环节',
    io: { input: '轮 3 题库 + 追问预案', output: '终面提问：架构视野 / 权衡决策 / 软素质 / 反问环节' },
  },
  {
    code: 'evaluator',
    name: '评估官',
    stage: '会中 + 会后',
    icon: 'Gauge',
    duty: '每次回答实时多维评分，评分必须引用回答原文作为依据',
    io: { input: '问题 + 回答原文（含追问上下文）', output: '五维实时评分，依据必须引用回答原文' },
  },
  {
    code: 'coach',
    name: '复盘教练',
    stage: '会后',
    icon: 'GraduationCap',
    duty: '生成总评报告：优势短板、逐题回顾与 30 天改进计划',
    io: { input: '全量对话记录 + 逐题评分', output: '总评报告：优势短板 / 逐题回顾 / 30 天改进计划' },
  },
]

/* ---------------- Agent 团队页：三链路分组（口径与设计书 4.1、AboutModal 一致） ---------------- */
export const AGENT_GROUPS = [
  {
    key: 'pre',
    label: '会前准备链',
    count: '4 个 Agent',
    desc: '三份材料变成考点地图与分轮题库：简历深挖 → 岗位画像 → 情报调研 → 出题官',
    agents: AGENT_WALL.filter((a) => a.stage === '会前'),
  },
  {
    key: 'mid',
    label: '面试执行链',
    count: '5 个 Agent',
    desc: '面试导演（Supervisor）统一调度：HR / 技术 / 总监三轮拟真，评估官全程实时评分',
    agents: AGENT_WALL.filter((a) => a.stage.includes('会中')),
  },
  {
    key: 'post',
    label: '会后复盘链',
    count: '1 个 Agent',
    desc: '复盘教练汇总全量对话与逐题评分，产出总评报告与 30 天改进计划',
    agents: AGENT_WALL.filter((a) => a.stage === '会后'),
  },
]

/* ---------------- 会前进度四阶段 ---------------- */
export const PREP_STEPS = [
  { key: 'resume', label: '简历分析', desc: 'A1 简历深挖：提炼亮点、疑点与深挖点' },
  { key: 'jd', label: '岗位解析', desc: 'A2 岗位画像：硬技能权重与隐性考察信号' },
  { key: 'intel', label: '联网调研', desc: 'A3 情报调研：业务、技术栈、动态与面试口碑' },
  { key: 'question', label: '生成题库', desc: 'A4 出题官：融合三份材料生成分轮题库' },
]

/* ---------------- A3 情报调研：固定 4 组查询维度（对齐设计书） ---------------- */
export const INTEL_DIMENSIONS = [
  { key: 'business', label: '业务与产品', query: '{公司} 产品 业务 主营', target: '公司做什么、核心产品线', field: 'business' },
  { key: 'tech', label: '技术栈与工程文化', query: '{公司} 技术栈 架构', target: '技术选型倾向（面试联想素材）', field: 'tech_stack_guess' },
  { key: 'news', label: '近期动态', query: '{公司} 融资 新闻', target: '新闻 / 融资 / 扩张（切入话题）', field: 'recent_news' },
  { key: 'reputation', label: '面试口碑', query: '{公司} 面试 流程 面经', target: '轮次数、考察风格', field: 'interview_reputation' },
]

/* ---------------- 示例材料（配置页「填入示例」） ---------------- */
export const DEMO_MATERIALS = {
  company: '示例科技',
  position: 'Agent 工程师',
  difficulty: 'normal',
  jdText:
    '岗位职责：1、负责企业级 AI Agent 平台的设计与开发，构建多 Agent 编排、工具调用与记忆体系；2、负责 RAG 检索增强链路建设：文档解析、向量化、召回与重排，持续优化召回质量与响应延迟；3、设计 Prompt 工程规范与上下文管理方案，控制 Token 成本与输出稳定性；4、建设 Agent 效果评估体系（任务成功率、幻觉率、端到端延迟），驱动版本迭代优化；5、与业务团队协作，将智能客服、数据分析等场景的 Agent 落地到生产环境。任职要求：1、本科及以上学历，计算机相关专业，3 年以上后端或算法开发经验，其中 1 年以上 LLM 应用开发经验；2、精通 Python，熟悉 LangChain / LangGraph / LlamaIndex 等至少一个框架，有 Function Calling 与 MCP 工具协议实践经验；3、熟悉 RAG 全链路：Embedding、向量数据库（Milvus / Qdrant 等）、Rerank 策略；4、有多 Agent 系统设计经验，理解 ReAct、任务规划与反思等范式，熟悉 FastAPI、Redis、消息队列等工程化组件；5、良好的沟通协作能力与 ownership，有 Agent 平台从 0 到 1 落地经验者优先。',
  resumeText:
    '基本信息：小明，本科·计算机科学与技术，3 年 Python 开发经验，其中 2 年 LLM 应用开发经验。工作经历：2023.06 至今 杭州某 AI 应用公司 · Agent 应用开发工程师：负责智能客服 Agent 平台，基于 LangGraph 编排多 Agent 协作（意图识别 / 工具调用 / 兜底），人工转接率从 35% 降至 12%；设计 RAG 知识库链路（文档解析 + 向量召回 + 重排），Top3 召回准确率从 68% 提升至 89%，答案幻觉投诉显著下降；搭建 Agent 评估流水线（任务成功率 / 引用忠实度 / 延迟），支撑平台每周迭代上线；封装 MCP 工具协议接入内部 20+ 业务系统，工具调用平均延迟降低 40%。2021.07-2023.05 某互联网公司 · 后端开发工程师：参与内容审核平台开发，负责规则引擎与消息消费链路，日均处理百万级请求；编写单元测试与上线脚本，核心模块测试覆盖率 75%。技术栈：Python / LangGraph / LangChain / FastAPI / Milvus / Redis / MCP / Docker / Prometheus。其他：持续输出 LLM 应用技术博客 20 余篇，擅长把复杂业务拆解为可编排的 Agent 工作流。',
}

/* ---------------- 小工具 ---------------- */
export function roundTypeOf(roundIndex) {
  return ROUND_TYPES[roundIndex] || 'hr'
}

export function personaOf(roundIndex) {
  return PERSONAS[roundTypeOf(roundIndex)]
}

export function excerpt(text, max = 42) {
  const t = String(text || '').trim().replace(/\s+/g, ' ')
  return t.length > max ? t.slice(0, max) + '…' : t
}

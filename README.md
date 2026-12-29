# [多Agent+LangGraph] AI 模拟面试系统 · 项目介绍

> 输入「目标公司 + 个人简历 + 岗位 JD」三份材料，10 个 AI Agent 协同完成
> **会前情报调研 → 三轮拟真面试 → 会后复盘报告** 全流程，支持文字与语音双模式。

| 项 | 说明 |
| --- | --- |
| 后端 | Python 3.10~3.12 · FastAPI · LangGraph 多 Agent 编排 · SQLAlchemy 2.0 (async) |
| 前端 | Vue 3 · Vite 5 · Pinia · Vue Router · TailwindCSS · pdfjs-dist |
| 存储 | MySQL 8.0（7 张业务表 + 4 张 LangGraph checkpoint 表）· Redis 7（可选，全场景自动降级） |
| 大模型 | DeepSeek `deepseek-v4-flash-vision-exp`（对话 / 评估 / 报告 / 图片识别，必配） |
| 语音 | 阿里云百炼 DashScope：Paraformer ASR + CosyVoice TTS（可选，不配则为纯文字面试） |
| 联网搜索 | 360 搜索免 key 直抓（默认）/ Bing 兜底 / Tavily / SearXNG 可选 |

---

## 一、项目亮点

### 1. 十个 AI Agent 协同的完整业务闭环

不是"单次问答 + 套模板"的静态对话，而是一支分工明确的 AI 面试官团队：

| 阶段 | Agent | 职责 |
| --- | --- | --- |
| 会前 | A1 简历深挖 | 把简历变成「考点地图」：亮点 / 疑点 / 深挖点 / 风险信号 |
| 会前 | A2 岗位画像 | JD 提炼为硬技能权重、软素质、隐性考察信号 |
| 会前 | A3 情报调研 | 联网采集公司业务、技术栈、近期动态、面试口碑，产出《公司情报卡》 |
| 会前 | A4 出题官 | 融合三份材料生成分轮题库与追问预案 |
| 会中 | A5 面试导演（Supervisor） | 决定追问 / 换题 / 换轮 / 结束，控制面试节奏 |
| 会中 | A6/A7/A8 三位面试官 | 王姐（HR 初面）→ 李工（技术面）→ 陈总（总监终面），人设、音色、考察重点各异 |
| 会中+会后 | A9 评估官 | 对每题回答实时四维评分（深度 / 表达 / 匹配 / 潜力） |
| 会后 | A10 复盘教练 | 生成总评文案、分轮小结、优势短板、30 天改进计划 |

### 2. 单图三入口的 LangGraph 编排

一张 `StateGraph` 通过 `route_entry` 按 `stage` 分发会前链、会中链、会后链三条业务链：

```
START ─(stage 条件路由)─┬─ preparing  → resume_analyst → jd_analyst → intel_researcher
                        │               → question_strategist → round_opener → END（挂起等候选人）
                        ├─ interviewing → evaluator → director ─CONTINUE→ interviewer → END（一次回答跑一圈）
                        │                        └REVIEW→ review_summarizer → coach → END
                        └─ reviewing  → review_summarizer → coach → END
```

面试本质是「有状态、有路由、可中断」的流程，Supervisor 模式天然匹配「导演调度三位面试官」的设定。

### 3. 导演路由的确定性兜底（防 LLM 幻觉）

导演 Agent 输出的 action 经四条确定性规则校验（非法动作修正、轮次边界钳制等）；LLM 不可用时退化为纯代码确定性决策，面试流程绝不卡死。

### 4. 「代码算、文案 LLM 写」的报告双轨制

总分、结论、五维雷达、分轮均分全部由代码基于全量评估记录**确定性计算**，并强制覆盖 LLM 输出的同名字段——报告数值 100% 可信，杜绝大模型幻觉污染；LLM 只负责分轮小结、逐题回顾、优势短板与改进计划等文案。

### 5. 全链路优雅降级矩阵

任何单点故障都不阻断核心文字面试流程，且降级必明示：

| 依赖 | 故障场景 | 降级路径 |
| --- | --- | --- |
| DeepSeek LLM | Key 缺失 / 超时 | 评估→中性分、导演→确定性决策、面试官→模板话术（2 字符分块伪流式）、报告→模板报告 |
| 语音 Key 未配 / 失败 | ASR/TTS 不可用 | 503 + 前端静默回退纯文字面试 |
| 联网搜索 | 风控 / 全空 / 配额耗尽 | 单组容错 → Bing 兜底 → 占位卡（前端「未联网」徽标） |
| Redis | 宕机 / 抖动 | 缓存→直查 MySQL；配额/进度→进程内 dict；health 显示 degraded |
| MySQL checkpoint | saver 初始化失败 | 自动降级 InMemorySaver |

### 6. 断线恢复与并发隔离

- LangGraph checkpoint 通过 `langgraph-checkpoint-mysql`（AIOMySQLSaver）落库 MySQL，`thread_id = session-{id}` 与会话一一对应；
- 会前进度、面试中断、报告生成三处均可断线续跑；
- stage 状态机校验（非 interviewing 提交返回 409）防重复提交与并发串扰。

### 7. 自研 POST-SSE 流式链路

`EventSource` 不支持 POST，前端用 `fetch + ReadableStream` 手写 SSE 帧解析；后端节点事件通过 `contextvars + asyncio.Queue` 透传到 HTTP 流；`X-Accel-Buffering: no` 禁用代理缓冲。事件协议包含 `token` / `round` / `director` / `evaluation` / `report_ready` / `done` / `error`，实现逐 token 打字机效果与实时评估面板联动。

### 8. 语音双模式

- **语音输入**：浏览器端 WebAudio 采集（回声消除 + 降噪）→ 线性插值降采样 16kHz → 前端手写 44 字节头编码 16bit PCM WAV → 百炼 Paraformer 中英混合转写 → 追加到草稿框可编辑后发送；
- **面试官朗读**：CosyVoice TTS 按轮次切换音色（`longwan_v2` / `longcheng_v2` / `longshu_v2`），支持自动朗读与单条点播；
- 音频不落库、服务端零转码，同步 SDK 统一 `asyncio.to_thread` 包裹防阻塞事件循环。

### 9. 多模态识图替代传统 OCR

简历/JD 图片由 DeepSeek vision 多模态模型识别（OpenAI 兼容 content blocks 内联 base64），PDF 由前端 pdfjs 本地提取文本层，`.txt/.md` 前端直读——链路简单、无本地推理依赖。

### 10. 多源搜索 Provider 抽象 + 两级缓存

360 免 key 直抓（预热 cookie + 随机间隔防风控 + `data-mdurl` 真实链接解析）为默认，Bing 兜底，Tavily / SearXNG 可配置切换；Redis 热缓存 + MySQL 24h 两级缓存，每日配额 INCR 原子计数（默认 100 次/天），缓存与配额对 provider 透明。

---

## 二、技术架构

### 2.1 分层架构

```
┌────────────────────────────────────────────────────────────────────┐
│                         前端层（Browser）                            │
│  Vue3 + Vite + TailwindCSS + Pinia + Vue Router + lucide + pdfjs   │
│  7 个视图：首页 / Agent 团队 / 面试配置 / 面试房间 / 复盘报告 /        │
│            历史 / 公司情报                                          │
│  fetch + ReadableStream 解析 POST-SSE；WebAudio 录音 WAV 编码        │
└──────────────┬─────────────────────────────────────────────────────┘
               │ REST(JSON) / FormData(图片识别、录音转写) / SSE(chat)
┌──────────────▼─────────────────────────────────────────────────────┐
│                       接入层（FastAPI）                              │
│  6 个路由模块 / Pydantic 校验 / CORS / 统一响应 {code,message,data} /│
│  三级异常处理 / SSE StreamingResponse / 16 个端点                    │
└──────────────┬─────────────────────────────────────────────────────┘
┌──────────────▼─────────────────────────────────────────────────────┐
│                       应用层（Services）                             │
│  session_service · search · cache · llm · voice · auth_util         │
└──────────────┬─────────────────────────────────────────────────────┘
┌──────────────▼─────────────────────────────────────────────────────┐
│               Agent 编排层（LangGraph StateGraph 单图三入口）        │
│  10 个 Agent 节点（pre_chain / interview_loop / review_chain）      │
│  AIOMySQLSaver checkpoint（失败降级 InMemory）                      │
└──────┬──────────────┬──────────────┬───────────────────────────────┘
┌──────▼──────┐ ┌─────▼──────┐ ┌────▼───────────┐
│  DeepSeek   │ │ 360/Bing/   │ │ 阿里云百炼      │
│ Chat/Vision │ │ Tavily/     │ │ ASR + TTS      │
└─────────────┘ │ SearXNG     │ └────────────────┘
                └────────────┘
┌────────────────────────────────────────────────────────────────────┐
│                              数据层                                  │
│  MySQL 8（7 张业务表 + 4 张 checkpoint 表，utf8mb4_bin）             │
│  Redis 7（intel:{company} 热缓存 / quota:intel:{date} 配额 /        │
│           prep:{sid} 会前进度，均带内存降级）                         │
└────────────────────────────────────────────────────────────────────┘
```

### 2.2 Agent 编排设计

- **状态**：`InterviewState`（`agents/state.py`），含 stage、当前轮次、题库、消息、评估等，`progress` 字段用 `operator.add` reducer 扁平化累积；
- **事件通道**：`agents/events.py` 用 `contextvars + asyncio.Queue` 把图节点深处产生的事件（token / evaluation / director / round）透传到 HTTP SSE 流；
- **Prompt 体系**：`agents/prompts.py` 集中管理 10 个 Agent 的 System Prompt、三位面试官人设、四类降级话术模板与轮次常量；
- **LLM 封装**：`services/llm.py` 中 ChatDeepSeek 惰性单例（timeout=120s、max_retries=1），提供 `stream_text`（流式）、`complete_json`（JSON mode + 平衡括号宽松抽取 + 重试）、`recognize_image`（vision）三种调用形态；温度按环节分层（出题 0.2 / 复盘 0.4 / 换轮 0.65 / 追问 0.75）；
- **产物归一化**：`normalize_insight` / `normalize_profile` / `normalize_card` 三套防御，钳制 LLM 输出类型漂移，避免前端渲染崩溃。

### 2.3 数据模型

7 张业务表：`user`、`interview_session`、`chat_message`、`interview_question`、`answer_evaluation`、`company_intel`、`report`；4 张 LangGraph checkpoint 表（`checkpoints`、`checkpoint_blobs`、`checkpoint_writes`、`checkpoint_migrations`）随 `mock_interview.sql` 预建，统一 `utf8mb4_bin`。

### 2.4 API 概览

统一响应 `{"code": 0, "message": "ok", "data": ...}`，认证走 JWT（72h，Bearer 可选，缺失回退 demo 用户）。核心端点：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login` | 登录/注册一步 |
| POST | `/api/sessions` | 创建会话（后台跑会前链，返回 202） |
| POST | `/api/sessions/{id}/prepare` | 幂等重启会前链（断线续跑） |
| GET | `/api/sessions` / `{id}` | 列表 / 详情（camelCase 全量字段） |
| POST | `/api/sessions/{id}/chat` | 提交回答（**SSE 流式**） |
| POST | `/api/sessions/{id}/finish` | 提前结束 → 会后链 |
| GET | `/api/sessions/{id}/report` | 复盘报告 |
| GET | `/api/intel?company=` | 公司情报卡（两级缓存 → 联网） |
| POST | `/api/ocr` | 图片简历/JD 识别 |
| POST | `/api/voice/transcribe` / `/tts` | 语音转写 / 语音合成 |
| GET | `/api/health` | 依赖状态总览（mysql/redis/llm/voice/search/checkpointer） |

### 2.5 工程目录

```
mock-interview/
├── mock_interview.sql                # 11 张表结构 + 演示数据
├── server/
│   ├── run.py                        # 启动入口（python run.py）
│   ├── requirements.txt
│   ├── .env                          # 环境变量（不提交 Git）
│   └── app/
│       ├── main.py                   # lifespan / CORS / 路由挂载 / 健康检查 / 异常处理
│       ├── config.py                 # Pydantic Settings（extra=allow）
│       ├── db.py / schemas.py / models/
│       ├── api/                      # auth / session / chat / report / ocr / voice
│       ├── agents/                   # 图装配 / state / events / prompts / nodes/
│       └── services/                 # llm / search / cache / session_service / voice / auth_util
└── web/
    ├── vite.config.js                # /api 代理 → 127.0.0.1:8000
    └── src/
        ├── views/                    # Home / Agents / Setup / Room / Report / History / Intel
        ├── components/               # EvalPanel / RadarChart / MessageBubble / RoundTransition 等 11 个
        ├── stores/                   # session.js / room.js
        ├── api/                      # http.js（fetch 封装）/ sse.js（POST-SSE）
        ├── composables/              # useRecorder.js / useSpeech.js
        └── constants/ utils/         # 人设、难度、示例材料 / 时间格式化
```

---

## 三、核心业务流程

1. **面试创建**：3 步表单（公司岗位 → JD → 简历）→ `POST /api/sessions` 返回 202 → 后台执行会前链（四阶段进度轮询）→ 生成题库并输出 HR 开场白 → 进入 interviewing；
2. **问答循环**：候选人提交回答 → `POST /chat` 建立 SSE → evaluator 评分（`evaluation` 事件）→ director 决策（`director` 事件）→ 面试官流式生成（`token` 事件，换轮时先发 `round` 事件触发全屏过场）→ `done` 结束本轮；
3. **提前结束**：确认弹窗 → `forceEnd: true` 走 chat SSE 完整 END 流程 → 会后链 → `report_ready` → 自动跳转报告页；
4. **复盘报告**：总评结论卡（得分 / 录用倾向 / 分轮均分 / 五维雷达）→ 分轮小结 → 逐题回顾 → 优势短板 → 30 天改进计划 → 导出 Markdown。

---

## 四、部署

### 4.1 环境要求

| 软件 | 版本 | 必需性 |
| --- | --- | --- |
| Python | 3.10 ~ 3.12（勿用 3.13+） | 必需 |
| Node.js | ≥ 18（推荐 20+） | 必需 |
| MySQL | ≥ 8.0 | 必需 |
| Redis | ≥ 5.0 | 可选（不装自动降级） |
| DeepSeek API Key | — | 必需（LLM 功能） |
| DashScope API Key | — | 可选（仅语音） |

### 4.2 本地部署（开发 / 演示）

**第一步：初始化数据库**

```sql
CREATE DATABASE IF NOT EXISTS mock_interview
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;
```

```bash
# 在项目根目录执行（utf8mb4 参数不可省略，否则中文乱码）
mysql -u root -p --default-character-set=utf8mb4 mock_interview < mock_interview.sql
```

导入后应有 7 张业务表 + 4 张 checkpoint 表（缺 checkpoint 表会导致断线恢复降级为 memory）。

**第二步：配置 `server/.env`**

```ini
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=你的MySQL密码
DB_NAME=mock_interview

REDIS_URL=redis://127.0.0.1:6379/0

DEEPSEEK_API_KEY=sk-你的DeepSeek密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash-vision-exp

# 可选：语音
DASHSCOPE_API_KEY=sk-你的DashScope密钥
VOICE_ASR_MODEL=paraformer-realtime-v2
VOICE_TTS_MODEL=cosyvoice-v2
VOICE_HR=longwan_v2
VOICE_TECH=longcheng_v2
VOICE_DIRECTOR=longshu_v2

# 可选：联网搜索（默认 so 免 key）
SEARCH_PROVIDER=so
SEARCH_DAILY_QUOTA=100

JWT_SECRET=请改成一串随机字符
JWT_EXPIRE_HOURS=72
HOST=0.0.0.0
PORT=8000
CORS_ORIGINS=*
```

> 安全提示：`JWT_SECRET` 务必改为随机字符串；`.env` 含密钥，切勿提交 Git。

**第三步：启动后端**

```bash
cd server
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
python run.py
```

**第四步：启动前端**

```bash
cd web
npm install
npm run dev
```

**第五步：验证**

- 访问 `http://127.0.0.1:8000/api/health`：期望 `mysql: up`、`llm: ready`、`checkpointer: mysql`；`redis: degraded`、`voice: missing-key` 可接受；
- 浏览器打开 `http://localhost:5173`，注册登录 → 新建面试 → 面试官回复逐字上屏（SSE）即全链路打通。

> 详细步骤与 FAQ 见 `项目启动部署教程/项目启动部署教程.md`。

### 4.3 生产部署建议（Nginx + Uvicorn）

项目当前仅提供本机启动脚本，上生产建议按以下方式部署（供参考）：

**1）构建前端静态产物**

```bash
cd web
npm install
npm run build        # 产物在 web/dist/
```

**2）后端进程常驻**（`server/` 目录，虚拟环境内）

```bash
pip install "uvicorn[standard]"
# 单进程即可（图状态在 MySQL checkpoint，但 _running_prep 等进程内状态建议单 worker）
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

可用 systemd（Linux）或 pm2/NSSM（Windows）托管进程；也可 `python run.py` 配合守护进程。

**3）Nginx 反代**（同时托管前端与 `/api`，并禁用 SSE 缓冲）

```nginx
server {
    listen 80;
    server_name your-domain.com;

    root /path/to/web/dist;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        # SSE 关键：关闭代理缓冲与缓存
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
    }

    location / {
        try_files $uri $uri/ /index.html;   # SPA 路由回退
    }
}
```

> 后端 SSE 响应已带 `X-Accel-Buffering: no`，但仍建议 Nginx 层显式 `proxy_buffering off`。

**4）生产环境配置收紧**

- `CORS_ORIGINS` 改为实际域名白名单（如 `https://your-domain.com`），不要保留 `*`；
- `JWT_SECRET` 使用高强度随机串；`.env` 权限最小化；
- MySQL / Redis 使用独立账号与密码，不要外网暴露端口；
- 如有多实例需求：Redis 配额计数为原子 INCR（多实例安全），但会前链 `_running_prep` 去重与会前进度降级路径为进程内状态，建议单 worker 或前置会话粘滞。

**5）检查清单**

- [ ] `GET /api/health` 全部为期望状态（`checkpointer: mysql`）；
- [ ] 注册登录、创建面试、SSE 逐字输出、报告生成全流程验证；
- [ ] 断线恢复验证：面试中刷新页面可回放消息并继续；
- [ ] `mock_interview.sql` 的演示数据如有需要可清理。

---

## 五、配套文档

| 文档 | 路径 |
| --- | --- |
| 系统功能架构设计书 | `系统功能架构设计书/系统功能架构设计书.md` |
| 技术难点与解决方案（24 个难点） | `技术难点与解决方案/技术难点与解决方案.md` |
| 项目启动部署教程（含 FAQ） | `项目启动部署教程/项目启动部署教程.md` |
| 项目开发笔记（17 篇） | `项目开发笔记/` |
| 项目简历模板 | `项目简历模板/项目简历模板.md` |
| 项目面试问题合集 | `项目面试问题合集/项目面试问题合集.md` |

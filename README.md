# 职迹 · 面向计算机类应届生的大模型求职能力分析与学习规划平台

产品名「职迹」。面向计算机类应届毕业生、聚焦初级软件开发岗位求职场景的 Web 平台，
核心闭环为：**材料整理 → 能力证据提炼 → 岗位差距分析 → 简历生成 → 学习计划**。

> 首期原型已完成上述完整闭环，并实现资料导出/删除与 AI 调用授权管理。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3 + Element Plus + ECharts + Vite |
| 后端 | Python FastAPI + SQLAlchemy |
| 数据库 | SQLite（默认，零配置；可切换 MySQL） |
| 大模型 | DeepSeek API（能力抽取 / 差距分析 / 简历与学习计划生成） |

## 目录结构

```
project/
├── backend/               # FastAPI 后端
│   ├── main.py            # 入口 + 所有路由
│   ├── ai.py              # 大模型调用封装（抽取 / 差距分析 / 简历 / 学习计划）
│   ├── database.py        # 数据库连接（可切换 MySQL）
│   ├── models.py          # ORM 模型
│   ├── schemas.py         # Pydantic 请求/响应模型
│   ├── requirements.txt   # Python 依赖
│   └── zhiji.db           # SQLite 数据库文件（自动生成，已被 .gitignore 忽略）
├── frontend/              # Vue 3 前端
│   ├── src/App.vue        # 材料管理 + 全局导航
│   ├── src/DashboardView.vue      # 个人成长数据看板（默认首页）
│   ├── src/AbilitiesView.vue      # 能力证据
│   ├── src/GapAnalysisView.vue    # 岗位差距分析 + 学习计划生成
│   ├── src/StudyPlanView.vue      # 学习计划看板
│   ├── src/InterviewView.vue      # 面试自测、逐题点评与历史复盘
│   ├── src/SettingsView.vue       # 设置（AI 授权 / 导出 / 清空）
│   ├── src/resumeTemplate.js      # 简历 HTML 模板
│   ├── src/api.js         # 后端接口封装
│   └── src/main.js        # 应用入口
├── .gitignore
└── README.md
```

## 运行步骤

### 1. 启动后端（端口 8000）

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --port 8000
```

启动后可在「设置 → DeepSeek API Key」中填写用户自己的模型密钥，所有 AI 功能会优先使用该密钥。
也可以继续通过 `backend/.env` 配置环境级备用密钥（该文件已被 .gitignore 忽略）：

```
DEEPSEEK_API_KEY=你的密钥
```

### 2. 启动前端（端口 5173）

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://localhost:5173 即可使用，接口文档见 http://localhost:8000/docs。

## 已实现功能

### 个人成长数据看板
- 默认首页展示材料、已确认能力、学习任务完成率和面试自测四项核心指标
- 按关键词聚合已确认能力，使用 ECharts 雷达图展示能力维度分布
- 环形图展示已完成 / 进行中 / 待开始任务占比
- 展示最近 5 条高优先级待完成任务，可跳转到学习计划
- 展示历次已完成面试的综合得分趋势
- 所有图表支持响应式缩放和空数据提示

### 材料管理
- 笔记 / 成果两个分区（`kind` 字段区分）
- 多层文件夹树、新建 / 重命名 / 删除
- 上传整个文件夹（保持原目录结构），单文件上限 20 MB
- 文档递归展示（父文件夹下所有子文件夹的文档一并列出）
- Markdown 编辑与预览、全局搜索、列表与预览区高度可拖动

### 能力证据
- 按材料来源分类抽取：笔记→技能、项目→项目、成果→成果
- 支持勾选文档抽取、右键文件夹整目录抽取（多批并发）
- 确认 / 编辑 / 删除 / 批量确认 / 批量删除
- **手动添加**能力条目（不调用 AI，秒出）

### 岗位差距分析
- 粘贴 JD，对照已确认能力逐项比对
- 输出「已匹配 / 证据较弱 / 暂缺待补足」三类报告
- 分析结果自动保存，JD、能力证据和模型未变化时直接复用，不重复消耗模型额度
- 支持查看历史分析，或手动「重新分析」生成新版本

### 简历
- 按目标岗位生成专业技能栏目
- 生成完整简历（个人信息 + 教育 + 技能 + 项目 + 成果 + 自我评价），套用 HTML 模板
- 支持证件照、个人信息持久化保存
- 浏览器打印为 PDF

### 学习计划
- 依据差距报告生成分阶段计划（阶段 / 任务 / 对应差距项 / 预期产出）
- 任务支持待开始 / 进行中 / 已完成三态和高中低优先级
- 任务可编辑、删除，并在成长看板中统计完成率
- 保存至数据库，独立看板长期追踪

### 面试自测
- 输入目标岗位 JD，或复用历史面试中的 JD
- 自动快照已确认能力证据，结合 JD 逐题生成针对性面试题
- 支持项目深挖 / 专业基础 / 综合行为面三种考察重点，3 题或 5 题配置
- 提交回答后生成分数、评级、亮点、缺失点和优化参考回答
- 回答较浅时可继续追问，模拟面试官深挖
- 全部完成后生成综合复盘，历史记录可随时回看和继续作答
- 可将复盘中的薄弱项一键转换为学习计划任务

### 笔记问答（扩展）
- 在笔记范围内本地检索片段（字符二元组匹配），再交给模型回答
- 答案标注来源文档，依据不足时明确提示
- 不依赖向量库，无额外依赖
- 支持「回忆自测」：按主题检索笔记，也可从全部笔记随机抽题
- AI 根据笔记逐题提问，用户作答后给出得分、答对要点、遗漏点和参考答案

### 设置
- **AI 调用授权开关**：关闭后所有 AI 接口拒绝调用，不向模型发送资料
- 用户填写自己的 DeepSeek API Key，整个网站的 AI 功能共享该密钥和调用额度
- 密钥只保存在本机后端数据库，接口不回显，也不包含在资料导出中，可随时替换或删除
- 导出全部资料（JSON）
- 清空所有资料（需输入确认）
- 运行状态：模型名、密钥是否配置、数据库连通、数据量统计、最近 5xx 记录（不含内容）
- 测试模型连接

### 帮助
- 首次打开自动展示使用指引（三步流程 + 隐私说明），顶部「帮助」可随时重新打开

## 数据存储

所有数据保存在 `backend/zhiji.db`（SQLite 单文件，零配置）：

- **folders**：文件夹节点。`parent_id` 自关联实现多层嵌套；`kind` 区分笔记 / 成果。
- **documents**：文档。`doc_type` 区分文本 / 图片（图片存 base64），`description` 保存图片的奖项描述。
- **abilities**：能力证据。`kind`（skill / project / achievement）、`source` 追溯来源文档、`confirmed` 确认状态。
- **study_tasks**：学习任务。任务名、对应差距项、预期产出、完成状态、进度状态和优先级。
- **gap_analyses**：岗位分析历史、输入指纹、能力快照和差距报告。
- **interview_sessions**：面试配置、已确认能力快照、状态和综合复盘。
- **interview_turns**：主问题、追问、回答与逐题点评，支持刷新后恢复进度。
- **resume_profile**：简历个人信息（单条，持久化）。
- **settings**：全局设置（AI 授权开关、用户 API Key）。

## 接口一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 |
| GET | `/api/folders?kind=note` | 列出某分区的文件夹 |
| POST | `/api/folders` | 新建文件夹 |
| PUT | `/api/folders/{id}` | 重命名文件夹 |
| DELETE | `/api/folders/{id}` | 删除文件夹（含子文件夹与文档） |
| GET | `/api/folders/{id}/documents` | 列出某文件夹下的文档 |
| GET | `/api/folders/{id}/documents/recursive` | 递归列出（含子文件夹） |
| GET | `/api/documents/{id}` | 文档详情 |
| POST | `/api/documents` | 新建文档 |
| PUT | `/api/documents/{id}` | 更新文档 |
| DELETE | `/api/documents/{id}` | 删除文档 |
| POST | `/api/upload-folder` | 上传整个文件夹（保持目录结构） |
| GET | `/api/search?q=` | 全局搜索 |
| POST | `/api/extract-abilities` | 抽取勾选文档的能力 |
| POST | `/api/extract-folder` | 抽取某文件夹全部文档 |
| GET | `/api/abilities` | 能力证据列表 |
| POST | `/api/abilities` | 手动新增能力 |
| PUT | `/api/abilities/{id}` | 更新能力 |
| DELETE | `/api/abilities/{id}` | 删除能力 |
| POST | `/api/abilities/batch-confirm` | 批量确认 |
| POST | `/api/abilities/batch-delete` | 批量删除 |
| POST | `/api/generate-resume-skills` | 生成简历专业技能栏目 |
| POST | `/api/generate-full-resume` | 生成完整简历 |
| POST | `/api/gap-analysis` | 岗位差距分析 |
| GET | `/api/gap-analyses` | 查询已保存的岗位分析历史 |
| POST | `/api/generate-study-plan` | 生成学习计划 |
| POST | `/api/tasks` | 批量保存学习任务 |
| GET | `/api/tasks` | 查询学习任务 |
| PUT | `/api/tasks/{id}` | 更新任务状态 |
| DELETE | `/api/tasks/{id}` | 删除任务 |
| GET | `/api/dashboard/stats` | 汇总成长看板全部指标和图表数据 |
| POST | `/api/interviews` | 创建面试并快照已确认能力 |
| GET | `/api/interviews` | 查询历史面试，可复用历史 JD |
| GET | `/api/interviews/{id}` | 查询面试详情、问题和复盘 |
| POST | `/api/interviews/{id}/next-question` | 生成下一道主问题 |
| POST | `/api/interviews/{id}/turns/{turn_id}/answer` | 提交回答并生成点评 |
| POST | `/api/interviews/{id}/turns/{turn_id}/followup` | 针对回答生成追问 |
| POST | `/api/interviews/{id}/complete` | 生成综合面试复盘 |
| GET | `/api/resume-profile` | 读取简历个人信息 |
| PUT | `/api/resume-profile` | 保存简历个人信息 |
| GET | `/api/settings` | 读取设置 |
| PUT | `/api/settings` | 更新 AI 授权、保存或删除用户 API Key |
| POST | `/api/ask` | 笔记问答（检索 + 回答 + 来源） |
| POST | `/api/generate-quiz` | 根据笔记生成回忆自测题 |
| POST | `/api/grade-quiz-answer` | 批改一道回忆题 |
| GET | `/api/export-data` | 导出全部资料 |
| DELETE | `/api/all-data` | 清空全部资料 |
| GET | `/api/system-status` | 运行状态（模型/密钥/数据库/错误记录） |
| POST | `/api/system-status/test` | 测试模型连通性 |

## 切换 MySQL（可选）

默认使用 SQLite 便于本地直接运行。切换方式：

1. 安装驱动：`pip install pymysql`
2. 设置环境变量后再启动后端：

```bash
# Windows (PowerShell)
$env:DATABASE_URL = "mysql+pymysql://用户名:密码@localhost/zhiji?charset=utf8mb4"
uvicorn main:app --port 8000
```

## 后续计划

- [ ] 自动化测试（当前无测试用例，关键流程靠手工验证）
- [ ] AI 调用支持取消与重试（需求 3.7.4 要求超时后允许取消/重试）

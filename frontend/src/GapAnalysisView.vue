<template>
  <div class="gap-view">
    <!-- JD 录入区 -->
    <section class="jd-panel">
      <div class="jd-header">
        <span class="panel-title">岗位要求与差距分析</span>
        <span class="panel-sub">粘贴一份目标岗位描述，系统将对照你「已确认的能力证据」逐项分析</span>
      </div>
      <el-input
        v-model="jdText"
        type="textarea"
        :rows="6"
        resize="none"
        placeholder="例如：初级 C++ 后端开发工程师，要求熟练掌握 C++ 与 STL、熟悉 Linux 与网络编程、熟悉 MySQL/Redis……"
      />
      <div class="jd-actions">
        <el-button type="primary" :loading="analyzing" :disabled="!jdText.trim()" @click="analyze">
          {{ analyzing ? '分析中…' : '开始分析' }}
        </el-button>
        <el-button @click="loadExample">填入示例 JD</el-button>
        <el-button :disabled="!jdText" @click="clear">清空</el-button>
      </div>
    </section>

    <!-- 未分析空状态 -->
    <section v-if="!report" class="gap-empty">
      <el-empty description="粘贴 JD 并点击「开始分析」，这里将展示左右对比结果" />
    </section>

    <template v-else>
      <!-- 对比视图：左 JD 原文，右分析报告 -->
      <section class="gap-content">
        <div class="gap-left">
          <div class="col-header"><span class="col-title">JD 原文</span></div>
          <pre class="jd-original">{{ jdText }}</pre>
        </div>

        <div class="gap-right">
          <div class="col-header">
            <span class="col-title">差距分析报告</span>
            <span class="report-summary">{{ report.summary }}</span>
          </div>

          <div class="report-body">
            <!-- 已匹配 -->
            <div class="report-group">
              <div class="group-title">
                <el-tag type="success" size="small">已匹配</el-tag>
                <span class="group-count">{{ report.matched.length }} 项</span>
              </div>
              <div v-for="(item, i) in report.matched" :key="'m' + i" class="report-card card-match">
                <div class="req">{{ item.requirement }}</div>
                <div class="line"><span class="label">能力依据：</span>{{ item.evidence }}</div>
                <div class="line"><span class="label">来源：</span>{{ item.source }}</div>
              </div>
            </div>

            <!-- 证据较弱 -->
            <div class="report-group">
              <div class="group-title">
                <el-tag type="warning" size="small">证据较弱</el-tag>
                <span class="group-count">{{ report.weak.length }} 项</span>
              </div>
              <div v-for="(item, i) in report.weak" :key="'w' + i" class="report-card card-weak">
                <div class="req">{{ item.requirement }}</div>
                <div class="line"><span class="label">现有依据：</span>{{ item.evidence }}</div>
                <div class="line"><span class="label">差距：</span>{{ item.gap }}</div>
              </div>
            </div>

            <!-- 暂缺 -->
            <div class="report-group">
              <div class="group-title">
                <el-tag type="danger" size="small">暂缺（待补足）</el-tag>
                <span class="group-count">{{ report.missing.length }} 项</span>
              </div>
              <div v-for="(item, i) in report.missing" :key="'x' + i" class="report-card card-missing">
                <div class="req">{{ item.requirement }}</div>
                <div class="line"><span class="label">建议：</span>{{ item.suggestion }}</div>
              </div>
            </div>
          </div>

          <!-- 学习计划生成入口 -->
          <div class="plan-cta">
            <el-button type="primary" size="large" :loading="generatingPlan" @click="generatePlan">
              {{ generatingPlan ? '生成中…' : '生成专属学习计划' }}
            </el-button>
          </div>
        </div>
      </section>

      <!-- 学习计划展示区（Timeline） -->
      <section v-if="plan" class="plan-panel">
        <div class="plan-header">
          <span class="plan-title">专属学习计划</span>
          <span class="plan-sub">根据差距分析自动生成，可自行勾选完成、编辑或删除任务</span>
        </div>
        <div class="plan-body">
          <el-timeline>
            <el-timeline-item
              v-for="(stage, si) in plan"
              :key="si"
              :timestamp="stage.stage"
              placement="top"
              type="primary"
            >
              <div class="stage-tasks">
                <div
                  v-for="(task, ti) in stage.tasks"
                  :key="task.id"
                  class="task-card"
                  :class="{ done: task.done }"
                >
                  <el-checkbox v-model="task.done" class="task-check" />
                  <div class="task-main">
                    <div class="task-title">{{ task.title }}</div>
                    <div class="task-meta">
                      <span class="meta-label">对应 JD 要求：</span>{{ task.requirement }}
                    </div>
                    <div class="task-meta">
                      <span class="meta-label">预期产出：</span>{{ task.output }}
                    </div>
                  </div>
                  <div class="task-actions">
                    <el-button size="small" @click="editTask(si, ti)">编辑</el-button>
                    <el-button size="small" type="danger" @click="removeTask(si, ti)">删除</el-button>
                  </div>
                </div>
                <el-empty v-if="!stage.tasks.length" description="该阶段暂无任务" :image-size="50" />
              </div>
            </el-timeline-item>
          </el-timeline>
        </div>
        <div class="plan-footer">
          <el-button type="primary" :loading="savingPlan" @click="savePlan">
            {{ savingPlan ? '保存中…' : '保存至我的计划' }}
          </el-button>
        </div>
      </section>
    </template>

    <!-- 编辑任务弹窗 -->
    <el-dialog v-model="editVisible" title="编辑学习任务" width="540px">
      <el-form label-width="96px" @submit.prevent>
        <el-form-item label="任务标题">
          <el-input v-model="editForm.title" />
        </el-form-item>
        <el-form-item label="对应 JD 要求">
          <el-input v-model="editForm.requirement" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="预期产出">
          <el-input v-model="editForm.output" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveTask">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { saveTasks } from './api'

const jdText = ref('')
const analyzing = ref(false)
const report = ref(null)

const plan = ref(null)
const generatingPlan = ref(false)
const savingPlan = ref(false)
const editVisible = ref(false)
const editForm = ref({ stageIndex: null, taskIndex: null, title: '', requirement: '', output: '' })

const exampleJd = `岗位名称：初级 C++ 后端开发工程师

岗位职责：
1. 参与服务端模块的设计与开发；
2. 负责接口性能优化与问题排查。

任职要求：
1. 熟练掌握 C++，熟悉 STL 与现代 C++ 特性；
2. 熟悉 Linux 开发环境，掌握进程/线程与网络编程；
3. 熟悉 TCP/IP、Socket 网络编程；
4. 熟悉 MySQL、Redis 等数据库与缓存；
5. 熟悉常见数据结构与算法；
6. 了解 Docker、Git 等常用开发工具；
7. 了解分布式系统、微服务者优先。`

// Mock：模拟大模型返回的逐项比对结果
const mockReport = {
  summary: '共识别 7 项岗位要求：已匹配 3 项、证据较弱 2 项、暂缺 2 项。',
  matched: [
    {
      requirement: '熟练掌握 C++，熟悉 STL 与现代 C++ 特性',
      evidence: 'C++ 现代特性（智能指针、右值引用、RAII 等）',
      source: 'C++ 学习笔记.md',
    },
    {
      requirement: '熟悉 Linux 开发环境，掌握进程/线程',
      evidence: 'Linux 进程/线程生命周期与内存布局',
      source: 'Linux 学习笔记.md',
    },
    {
      requirement: '熟悉 MySQL、Redis 等数据库与缓存',
      evidence: 'Redis 持久化、主从复制、哨兵高可用与集群',
      source: 'Redis 学习笔记.md',
    },
  ],
  weak: [
    {
      requirement: '熟悉 TCP/IP、Socket 网络编程',
      evidence: '有网络协议相关的学习笔记',
      gap: '缺少实际 Socket 项目或可核实的实践成果',
    },
    {
      requirement: '熟悉常见数据结构与算法',
      evidence: '有算法整理笔记',
      gap: '缺少刷题记录或项目中的应用证明',
    },
  ],
  missing: [
    {
      requirement: '了解 Docker、Git 等常用开发工具',
      suggestion: '补充 Git / Docker 的使用记录或相关学习笔记',
    },
    {
      requirement: '了解分布式系统、微服务',
      suggestion: '学习分布式基础概念，补充一篇学习笔记或项目实践',
    },
  ],
}

/*
 * Mock 学习计划数据（模拟大模型返回的结构化 JSON）
 * 结构说明：
 *   stage  —— 阶段名称（如「第一阶段：核心短板速查」）
 *   tasks[] —— 该阶段的任务清单，每项含：
 *     title       —— 任务标题
 *     requirement —— 对应 JD 要求（标明补足的是哪条「证据较弱」或「暂缺」项）
 *     output      —— 预期产出（学习笔记 / Demo 代码等）
 *     done        —— 完成状态（前端 Checkbox 切换）
 */
const mockPlan = [
  {
    stage: '第一阶段：核心短板速查',
    tasks: [
      {
        id: 1,
        title: 'Socket 网络编程实战',
        requirement: '熟悉 TCP/IP、Socket 网络编程（证据较弱）',
        output: '产出一个 C++ 简易 Echo 服务器的 Demo 代码',
        done: false,
      },
      {
        id: 2,
        title: '数据结构与算法刷题',
        requirement: '熟悉常见数据结构与算法（证据较弱）',
        output: '完成 20 道经典题，产出一篇刷题笔记',
        done: false,
      },
    ],
  },
  {
    stage: '第二阶段：工程工具与基础补全',
    tasks: [
      {
        id: 3,
        title: 'Git 与 Docker 上手',
        requirement: '了解 Docker、Git 等常用开发工具（暂缺）',
        output: '产出一篇 Git / Docker 常用命令学习笔记',
        done: false,
      },
      {
        id: 4,
        title: '分布式系统入门',
        requirement: '了解分布式系统、微服务（暂缺）',
        output: '产出一篇分布式基础概念学习笔记 + 阅读清单',
        done: false,
      },
    ],
  },
]

function loadExample() {
  jdText.value = exampleJd
}

function clear() {
  jdText.value = ''
  report.value = null
  plan.value = null
}

async function analyze() {
  if (!jdText.value.trim()) return
  analyzing.value = true
  report.value = null
  plan.value = null
  // 模拟大模型分析耗时
  await new Promise((r) => setTimeout(r, 1200))
  report.value = mockReport
  analyzing.value = false
}

async function generatePlan() {
  generatingPlan.value = true
  plan.value = null
  // 模拟大模型生成学习计划耗时
  await new Promise((r) => setTimeout(r, 1000))
  // 深拷贝，保证每次「重新生成」互不影响
  plan.value = JSON.parse(JSON.stringify(mockPlan))
  generatingPlan.value = false
}

function editTask(si, ti) {
  const t = plan.value[si].tasks[ti]
  editForm.value = {
    stageIndex: si,
    taskIndex: ti,
    title: t.title,
    requirement: t.requirement,
    output: t.output,
  }
  editVisible.value = true
}

function saveTask() {
  const { stageIndex, taskIndex, title, requirement, output } = editForm.value
  const t = plan.value[stageIndex].tasks[taskIndex]
  t.title = title
  t.requirement = requirement
  t.output = output
  editVisible.value = false
  ElMessage.success('已保存')
}

async function removeTask(si, ti) {
  const t = plan.value[si].tasks[ti]
  try {
    await ElMessageBox.confirm(`删除任务「${t.title}」？`, '确认', { type: 'warning' })
  } catch {
    return
  }
  plan.value[si].tasks.splice(ti, 1)
  if (!plan.value[si].tasks.length) {
    plan.value.splice(si, 1)
  }
  ElMessage.success('已删除')
}

async function savePlan() {
  if (!plan.value) return
  const tasks = []
  for (const stage of plan.value) {
    for (const t of stage.tasks) {
      tasks.push({ title: t.title, requirement: t.requirement, output: t.output, done: !!t.done })
    }
  }
  if (!tasks.length) {
    ElMessage.warning('当前没有可保存的任务')
    return
  }
  savingPlan.value = true
  try {
    const saved = await saveTasks(tasks)
    ElMessage.success(`已保存 ${saved.length} 个任务到「学习计划」`)
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    savingPlan.value = false
  }
}
</script>

<style scoped>
.gap-view {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 16px 20px;
  gap: 14px;
}

.jd-panel {
  flex-shrink: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px 18px;
}
.jd-header {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 12px;
}
.panel-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}
.panel-sub {
  font-size: 12px;
  color: #909399;
}
.jd-actions {
  margin-top: 12px;
  display: flex;
  gap: 10px;
}

.gap-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.gap-content {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 14px;
}
.gap-left {
  flex: 0 0 320px;
  min-width: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.gap-right {
  flex: 1;
  min-width: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.col-header {
  flex-shrink: 0;
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
}
.col-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.report-summary {
  font-size: 12px;
  color: #909399;
}

.jd-original {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  margin: 0;
  padding: 14px 16px;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.8;
  color: #303133;
}

.report-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px 16px;
}
.report-group {
  margin-bottom: 20px;
}
.report-group:last-child {
  margin-bottom: 0;
}
.group-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
.group-count {
  font-size: 12px;
  color: #909399;
}
.report-card {
  border-radius: 6px;
  padding: 10px 12px;
  margin-bottom: 8px;
  border-left: 3px solid transparent;
  background: #fafafa;
}
.report-card:last-child {
  margin-bottom: 0;
}
.report-card .req {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 4px;
}
.report-card .line {
  font-size: 12px;
  color: #606266;
  line-height: 1.6;
}
.report-card .label {
  color: #909399;
}

.card-match {
  border-left-color: #67c23a;
  background: #f0f9eb;
}
.card-weak {
  border-left-color: #e6a23c;
  background: #fdf6ec;
}
.card-missing {
  border-left-color: #f56c6c;
  background: #fef0f0;
}

/* 学习计划生成入口 */
.plan-cta {
  flex-shrink: 0;
  padding: 12px 16px;
  border-top: 1px solid #ebeef5;
  display: flex;
  justify-content: center;
}

/* 学习计划展示区 */
.plan-panel {
  flex: 1;
  min-height: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.plan-header {
  flex-shrink: 0;
  display: flex;
  align-items: baseline;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
}
.plan-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.plan-sub {
  font-size: 12px;
  color: #909399;
}
.plan-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 20px;
}
.plan-footer {
  flex-shrink: 0;
  padding: 12px 16px;
  border-top: 1px solid #ebeef5;
  display: flex;
  justify-content: center;
}

.stage-tasks {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.task-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 12px 14px;
  background: #fafafa;
  transition: opacity 0.2s;
}
.task-card.done {
  opacity: 0.6;
}
.task-card.done .task-title {
  text-decoration: line-through;
  color: #909399;
}
.task-check {
  flex-shrink: 0;
  margin-top: 2px;
}
.task-main {
  flex: 1;
  min-width: 0;
}
.task-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.task-meta {
  font-size: 12px;
  color: #606266;
  line-height: 1.6;
  margin-top: 4px;
}
.task-meta .meta-label {
  color: #909399;
}
.task-actions {
  flex-shrink: 0;
  display: flex;
  gap: 8px;
}
</style>

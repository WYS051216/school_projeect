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
        @input="invalidateResult"
      />
      <div class="jd-actions">
        <el-button type="primary" :loading="analyzing" :disabled="!jdText.trim()" @click="analyze(false)">
          {{ analyzing ? '分析中…' : '开始分析' }}
        </el-button>
        <el-button v-if="report" :loading="analyzing" @click="analyze(true)">重新分析</el-button>
        <el-button @click="loadExample">填入示例 JD</el-button>
        <el-button :disabled="!jdText" @click="clear">清空</el-button>
        <el-button :loading="loadingHistory" @click="openHistory">
          已保存分析{{ historyItems.length ? `（${historyItems.length}）` : '' }}
        </el-button>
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
            <el-tag v-if="analysisMeta" :type="analysisMeta.cached ? 'success' : 'info'" size="small">
              {{ analysisMeta.cached ? '已复用保存结果' : '已保存新分析' }}
            </el-tag>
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

        <!-- 学习计划展示区（Timeline，右侧第三栏） -->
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

    <el-drawer v-model="historyVisible" title="已保存的岗位分析" size="440px">
      <div v-if="historyItems.length" class="analysis-history-list">
        <button
          v-for="item in historyItems"
          :key="item.id"
          class="analysis-history-item"
          @click="openSavedAnalysis(item)"
        >
          <div class="history-item-top">
            <span class="history-item-title">{{ item.target_position || '未命名岗位' }}</span>
            <span class="history-item-date">{{ formatDate(item.created_at) }}</span>
          </div>
          <div class="history-item-jd">{{ item.jd_text }}</div>
          <div class="history-item-meta">
            使用 {{ item.ability_count }} 条能力证据 · 已匹配 {{ item.report?.matched?.length || 0 }} 项
          </div>
        </button>
      </div>
      <el-empty v-else description="还没有保存过岗位分析" />
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { analyzeGap, generateStudyPlan, listGapAnalyses, saveTasks } from './api'

const jdText = ref('')
const analyzing = ref(false)
const report = ref(null)
const analysisMeta = ref(null)
const historyVisible = ref(false)
const historyItems = ref([])
const loadingHistory = ref(false)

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

function loadExample() {
  jdText.value = exampleJd
  invalidateResult()
}

function clear() {
  jdText.value = ''
  invalidateResult()
}

function invalidateResult() {
  report.value = null
  plan.value = null
  analysisMeta.value = null
}

async function analyze(forceRefresh = false) {
  if (!jdText.value.trim()) return
  analyzing.value = true
  report.value = null
  plan.value = null
  analysisMeta.value = null
  try {
    const result = await analyzeGap(jdText.value, '', forceRefresh)
    report.value = result
    analysisMeta.value = {
      analysis_id: result.analysis_id,
      ability_count: result.ability_count,
      analyzed_at: result.analyzed_at,
      cached: result.cached,
    }
    await loadHistory()
    ElMessage.success(
      result.cached
        ? `数据未变化，已复用 ${formatDate(result.analyzed_at)} 的分析结果`
        : '分析完成并已保存',
    )
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    analyzing.value = false
  }
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    historyItems.value = await listGapAnalyses()
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loadingHistory.value = false
  }
}

async function openHistory() {
  historyVisible.value = true
  await loadHistory()
}

function openSavedAnalysis(item) {
  jdText.value = item.jd_text
  report.value = item.report
  plan.value = null
  analysisMeta.value = {
    analysis_id: item.id,
    ability_count: item.ability_count,
    analyzed_at: item.created_at,
    cached: true,
  }
  historyVisible.value = false
}

function formatDate(value) {
  return value ? String(value).replace('T', ' ').slice(0, 16) : '—'
}

async function generatePlan() {
  generatingPlan.value = true
  plan.value = null
  try {
    const res = await generateStudyPlan(report.value)
    let id = 0
    plan.value = (res.stages || []).map((s) => ({
      stage: s.stage,
      tasks: (s.tasks || []).map((t) => ({ ...t, id: ++id })),
    }))
    if (!plan.value.length) ElMessage.warning('未生成任务，请重试')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    generatingPlan.value = false
  }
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

onMounted(loadHistory)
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
  flex: 0 0 260px;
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
  min-width: 0;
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

.analysis-history-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.analysis-history-item {
  width: 100%;
  padding: 13px 14px;
  text-align: left;
  background: #fafafa;
  border: 1px solid #e4e7ed;
  border-radius: 7px;
  cursor: pointer;
}
.analysis-history-item:hover {
  background: #f5f9ff;
  border-color: #a0cfff;
}
.history-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.history-item-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.history-item-date,
.history-item-meta {
  font-size: 12px;
  color: #909399;
}
.history-item-jd {
  margin: 7px 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: #606266;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>

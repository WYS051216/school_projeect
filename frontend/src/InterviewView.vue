<template>
  <div class="interview-view">
    <div class="module-header">
      <div>
        <div class="module-title">面试自测</div>
        <div class="module-sub">基于已确认能力与目标 JD 逐题模拟面试，完成后沉淀复盘与学习任务</div>
      </div>
      <div class="header-actions">
        <el-button :type="mode === 'setup' ? 'primary' : 'default'" size="small" @click="openSetup">开始自测</el-button>
        <el-button :type="mode === 'history' ? 'primary' : 'default'" size="small" @click="openHistory">历史记录</el-button>
      </div>
    </div>

    <section v-if="mode === 'setup'" class="setup-layout">
      <aside class="recent-panel">
        <div class="panel-heading">
          <span>最近自测</span>
          <el-button text size="small" @click="openHistory">全部</el-button>
        </div>
        <div v-if="sessions.length" class="recent-list">
          <button
            v-for="s in sessions.slice(0, 5)"
            :key="s.id"
            class="recent-item"
            @click="openSession(s.id)"
          >
            <span class="recent-title">{{ s.target_position }}</span>
            <span class="recent-meta">
              {{ focusLabel(s.focus) }} · {{ s.status === 'completed' ? `${s.report?.overall_score ?? '--'} 分` : '进行中' }}
            </span>
            <span class="recent-date">{{ formatDate(s.created_at) }}</span>
          </button>
        </div>
        <el-empty v-else description="还没有面试记录" :image-size="54" />
      </aside>

      <main class="config-panel">
        <div class="panel-heading">新建面试</div>
        <el-form label-position="top" @submit.prevent>
          <el-form-item label="目标岗位">
            <el-input v-model="form.target_position" maxlength="100" placeholder="例如：C++ 后端开发工程师" />
          </el-form-item>

          <el-form-item label="复用历史 JD">
            <el-select
              v-model="selectedJdId"
              clearable
              placeholder="可选，从最近面试中填入"
              style="width: 100%"
              @change="applyJd"
            >
              <el-option
                v-for="s in jdOptions"
                :key="s.id"
                :value="s.id"
                :label="`${s.target_position} · ${formatDate(s.created_at)}`"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="岗位 JD">
            <el-input
              v-model="form.jd_text"
              type="textarea"
              :rows="9"
              maxlength="30000"
              show-word-limit
              resize="none"
              placeholder="粘贴目标岗位职责和任职要求"
            />
          </el-form-item>

          <el-form-item label="考察重点">
            <el-radio-group v-model="form.focus" class="choice-group">
              <el-radio-button label="project">项目深挖</el-radio-button>
              <el-radio-button label="fundamentals">专业基础</el-radio-button>
              <el-radio-button label="behavioral">综合行为面</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="题目数量">
            <el-radio-group v-model="form.question_count">
              <el-radio-button :label="3">3 题</el-radio-button>
              <el-radio-button :label="5">5 题</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-form>

        <div class="ability-preview">
          <div class="preview-title">
            出题依据
            <el-tag size="small" type="success">{{ confirmedAbilities.length }} 条已确认能力</el-tag>
          </div>
          <div v-if="confirmedAbilities.length" class="ability-tags">
            <el-tag v-for="a in confirmedAbilities.slice(0, 6)" :key="a.id" size="small" effect="plain">
              {{ a.name }}
            </el-tag>
            <span v-if="confirmedAbilities.length > 6" class="more-count">等 {{ confirmedAbilities.length }} 条</span>
          </div>
          <div v-else class="preview-empty">暂无已确认能力，请先到「能力证据」页确认至少一条。</div>
        </div>

        <div class="config-footer">
          <el-button
            type="primary"
            size="large"
            :loading="starting"
            :disabled="!canStart"
            @click="startInterview"
          >
            开始面试
          </el-button>
        </div>
      </main>
    </section>

    <section v-else-if="mode === 'history'" class="history-panel">
      <div class="history-toolbar">
        <span class="panel-heading">全部自测记录</span>
        <el-button size="small" @click="loadSessions">刷新</el-button>
      </div>
      <div v-if="sessions.length" class="history-list">
        <button v-for="s in sessions" :key="s.id" class="history-card" @click="openSession(s.id)">
          <div class="history-main">
            <div class="history-title-row">
              <span class="history-title">{{ s.target_position }}</span>
              <el-tag :type="s.status === 'completed' ? 'success' : 'warning'" size="small">
                {{ s.status === 'completed' ? '已完成' : '进行中' }}
              </el-tag>
            </div>
            <div class="history-meta">
              {{ focusLabel(s.focus) }} · {{ s.question_count }} 题 · {{ formatDate(s.created_at) }}
            </div>
            <div v-if="s.report?.summary" class="history-summary">{{ s.report.summary }}</div>
          </div>
          <div class="history-score">
            <span v-if="s.report" class="score-number">{{ s.report.overall_score }}</span>
            <span v-else class="score-empty">未完成</span>
            <span class="score-caption">{{ s.status === 'completed' ? '综合得分' : '继续作答' }}</span>
          </div>
        </button>
      </div>
      <el-empty v-else description="还没有面试记录，先开始一次自测吧" />
    </section>

    <section v-else-if="mode === 'session' && session" class="session-panel">
      <div class="session-top">
        <div>
          <div class="session-title">{{ session.target_position }}</div>
          <div class="session-meta">{{ focusLabel(session.focus) }} · {{ mainTurns.length }} / {{ session.question_count }} 题</div>
        </div>
        <div class="session-actions">
          <el-tag size="small" effect="plain">能力快照 {{ session.ability_snapshot.length }} 条</el-tag>
          <el-button size="small" @click="openHistory">退出并保留进度</el-button>
        </div>
      </div>
      <el-progress
        :percentage="Math.round((answeredMainCount / session.question_count) * 100)"
        :show-text="false"
        class="session-progress"
      />

      <el-collapse class="jd-collapse">
        <el-collapse-item title="查看本次岗位 JD" name="jd">
          <pre class="jd-text">{{ session.jd_text }}</pre>
        </el-collapse-item>
      </el-collapse>

      <div v-if="currentMain" class="question-area">
        <div v-for="turn in currentQuestionTurns" :key="turn.id" class="turn-card">
          <div class="turn-heading">
            <el-tag :type="turn.kind === 'main' ? 'primary' : 'warning'" size="small">
              {{ turn.kind === 'main' ? `第 ${turn.position} 题` : '面试官追问' }}
            </el-tag>
            <div class="evidence-tags">
              <el-tag v-for="name in turn.evidence" :key="name" size="small" effect="plain">{{ name }}</el-tag>
            </div>
          </div>
          <div class="question-text">{{ turn.question }}</div>

          <template v-if="turn.answered_at">
            <div class="answer-block">
              <div class="block-label">你的回答</div>
              <div class="answer-text">{{ turn.answer }}</div>
            </div>
            <div v-if="turn.evaluation" class="evaluation">
              <div class="evaluation-head">
                <div class="score-wrap">
                  <span class="evaluation-score" :style="{ color: scoreColor(turn.evaluation.score) }">
                    {{ turn.evaluation.score }}
                  </span>
                  <span class="score-unit">分</span>
                </div>
                <el-tag :type="ratingTag(turn.evaluation.rating)" size="small">{{ turn.evaluation.rating }}</el-tag>
              </div>
              <div class="evaluation-grid">
                <div>
                  <div class="block-label good">回答亮点</div>
                  <ul v-if="turn.evaluation.highlights?.length" class="point-list">
                    <li v-for="(x, i) in turn.evaluation.highlights" :key="i">{{ x }}</li>
                  </ul>
                  <div v-else class="empty-point">暂无</div>
                </div>
                <div>
                  <div class="block-label bad">缺失或待补足</div>
                  <ul v-if="turn.evaluation.gaps?.length" class="point-list">
                    <li v-for="(x, i) in turn.evaluation.gaps" :key="i">{{ x }}</li>
                  </ul>
                  <div v-else class="empty-point">暂无</div>
                </div>
              </div>
              <el-collapse v-if="turn.evaluation.reference_answer" class="reference-collapse">
                <el-collapse-item title="查看优化后的参考回答" name="reference">
                  <div class="reference-text">{{ turn.evaluation.reference_answer }}</div>
                </el-collapse-item>
              </el-collapse>
            </div>
          </template>
        </div>

        <div v-if="answerTarget" class="answer-editor">
          <div class="answer-editor-title">
            {{ answerTarget.kind === 'followup' ? '回答追问' : '输入你的回答' }}
          </div>
          <el-input
            v-model="answerText"
            type="textarea"
            :rows="7"
            maxlength="10000"
            show-word-limit
            resize="none"
            placeholder="尽量说明技术原理、你的实际做法、取舍和结果"
            @keyup.ctrl.enter="submitAnswer"
          />
          <div class="answer-submit">
            <span>Ctrl + Enter 提交</span>
            <el-button
              type="primary"
              :loading="answering"
              :disabled="!answerText.trim()"
              @click="submitAnswer"
            >
              提交回答
            </el-button>
          </div>
        </div>

        <div v-if="currentMain.answered_at" class="question-actions">
          <el-button
            v-if="canFollowup"
            :loading="followingUp"
            @click="askFollowup"
          >
            继续追问
          </el-button>
          <el-button
            type="primary"
            :loading="loadingNext || completing"
            :disabled="!canAdvance"
            @click="nextOrComplete"
          >
            {{ nextButtonLabel }}
          </el-button>
        </div>
      </div>

      <div v-else class="question-empty">
        <el-empty description="正在准备第一道面试题" :image-size="60">
          <el-button type="primary" :loading="loadingNext" @click="loadNextQuestion">生成题目</el-button>
        </el-empty>
      </div>
    </section>

    <section v-else-if="mode === 'report' && session && session.report" class="report-panel">
      <div class="report-hero">
        <div>
          <div class="report-kicker">面试复盘 · {{ session.target_position }}</div>
          <div class="report-summary">{{ session.report.summary }}</div>
          <div class="report-meta">
            {{ focusLabel(session.focus) }} · {{ session.question_count }} 道核心题 · {{ formatDate(session.completed_at) }}
          </div>
        </div>
        <div class="overall-score" :style="{ borderColor: scoreColor(session.report.overall_score) }">
          <span class="overall-number" :style="{ color: scoreColor(session.report.overall_score) }">
            {{ session.report.overall_score }}
          </span>
          <span class="overall-label">综合得分</span>
        </div>
      </div>

      <div class="report-grid">
        <section class="report-card">
          <div class="report-card-title good">优势项</div>
          <ul v-if="session.report.strengths?.length" class="point-list">
            <li v-for="(x, i) in session.report.strengths" :key="i">{{ x }}</li>
          </ul>
          <div v-else class="empty-point">暂未总结出明显优势</div>
        </section>

        <section class="report-card">
          <div class="report-card-title bad">薄弱项与提升建议</div>
          <el-checkbox-group
            v-if="session.report.weaknesses?.length"
            v-model="selectedWeaknesses"
            class="weakness-list"
          >
            <el-checkbox v-for="(w, i) in session.report.weaknesses" :key="i" :label="i" class="weakness-item">
              <span>
                <strong>{{ w.title }}</strong>
                <span class="weakness-detail">{{ w.detail }}</span>
                <span class="weakness-suggestion">建议：{{ w.suggestion }}</span>
              </span>
            </el-checkbox>
          </el-checkbox-group>
          <div v-else class="empty-point">本次没有生成薄弱项</div>
          <div class="weakness-actions">
            <el-button
              type="primary"
              size="small"
              :loading="savingTasks"
              :disabled="!selectedWeaknesses.length || tasksAdded"
              @click="addWeaknessesToPlan"
            >
              {{ tasksAdded ? '已加入学习计划' : '加入学习计划' }}
            </el-button>
          </div>
        </section>
      </div>

      <section class="transcript-card">
        <div class="report-card-title">逐题记录</div>
        <el-collapse>
          <el-collapse-item
            v-for="main in mainTurns"
            :key="main.id"
            :title="`第 ${main.position} 题 · ${main.evaluation?.score ?? '--'} 分 · ${main.question}`"
            :name="main.id"
          >
            <div class="transcript-q">{{ main.question }}</div>
            <div class="transcript-block">
              <span class="transcript-label">回答</span>
              <span>{{ main.answer }}</span>
            </div>
            <div v-if="main.evaluation" class="transcript-eval">
              <span class="transcript-label">点评</span>
              <span>{{ main.evaluation.rating }}，{{ main.evaluation.highlights?.join('；') || '暂无亮点总结' }}</span>
            </div>
            <div v-for="f in followupsFor(main.id)" :key="f.id" class="followup-record">
              <div class="transcript-q">追问：{{ f.question }}</div>
              <div class="transcript-block"><span class="transcript-label">回答</span>{{ f.answer }}</div>
              <div v-if="f.evaluation" class="transcript-eval">
                <span class="transcript-label">点评</span>
                {{ f.evaluation.score }} 分，{{ f.evaluation.rating }}
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </section>

      <div class="report-footer">
        <el-button @click="openHistory">返回历史记录</el-button>
        <el-button type="primary" @click="openSetup">开始新的自测</el-button>
      </div>
    </section>

    <div v-else class="module-loading">
      <el-skeleton :rows="7" animated />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  answerInterviewQuestion,
  completeInterview,
  createInterview,
  followupInterviewQuestion,
  getInterview,
  listAbilities,
  listInterviews,
  nextInterviewQuestion,
  saveTasks,
} from './api'

const mode = ref('setup')
const sessions = ref([])
const confirmedAbilities = ref([])
const selectedJdId = ref(null)
const starting = ref(false)
const session = ref(null)
const turns = ref([])
const answerText = ref('')
const answering = ref(false)
const loadingNext = ref(false)
const followingUp = ref(false)
const completing = ref(false)
const selectedWeaknesses = ref([])
const savingTasks = ref(false)
const tasksAdded = ref(false)

const form = ref({
  target_position: '',
  jd_text: '',
  focus: 'fundamentals',
  question_count: 5,
})

const jdOptions = computed(() => {
  const seen = new Set()
  return sessions.value.filter((s) => {
    const key = `${s.target_position}\n${s.jd_text}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
})

const mainTurns = computed(() =>
  turns.value
    .filter((t) => t.kind === 'main')
    .slice()
    .sort((a, b) => a.position - b.position),
)

const answeredMainCount = computed(
  () => mainTurns.value.filter((t) => t.answered_at).length,
)

const currentMain = computed(() => mainTurns.value[mainTurns.value.length - 1] || null)

const currentFollowup = computed(() => {
  if (!currentMain.value) return null
  return turns.value.find(
    (t) => t.kind === 'followup' && t.parent_turn_id === currentMain.value.id,
  ) || null
})

const currentQuestionTurns = computed(() =>
  [currentMain.value, currentFollowup.value].filter(Boolean),
)

const answerTarget = computed(() => {
  if (currentFollowup.value && !currentFollowup.value.answered_at) return currentFollowup.value
  if (currentMain.value && !currentMain.value.answered_at) return currentMain.value
  return null
})

const canStart = computed(
  () =>
    form.value.target_position.trim()
    && form.value.jd_text.trim()
    && confirmedAbilities.value.length > 0,
)

const canFollowup = computed(
  () =>
    currentMain.value
    && currentMain.value.evaluation?.should_followup
    && !currentFollowup.value,
)

const canAdvance = computed(() => {
  const main = currentMain.value
  if (!main || !main.answered_at) return false
  return !currentFollowup.value || currentFollowup.value.answered_at
})

const isLastMain = computed(
  () =>
    Boolean(session.value)
    && mainTurns.value.length >= session.value.question_count,
)

const nextButtonLabel = computed(() => {
  const main = currentMain.value
  if (!main) return '生成第一题'
  if (!main.answered_at) return '请先提交回答'
  if (currentFollowup.value && !currentFollowup.value.answered_at) return '请先完成追问'
  return isLastMain.value ? '生成面试复盘' : '下一题'
})

function focusLabel(focus) {
  return {
    project: '项目深挖',
    fundamentals: '专业基础',
    behavioral: '综合行为面',
  }[focus] || focus
}

function formatDate(value) {
  return value ? String(value).replace('T', ' ').slice(0, 16) : '—'
}

function scoreColor(score) {
  if (score >= 80) return '#67c23a'
  if (score >= 60) return '#409eff'
  if (score >= 40) return '#e6a23c'
  return '#f56c6c'
}

function ratingTag(rating) {
  return {
    优秀: 'success',
    良好: '',
    一般: 'warning',
    待提升: 'danger',
  }[rating] || 'info'
}

function replaceTurn(updated) {
  const i = turns.value.findIndex((t) => t.id === updated.id)
  if (i >= 0) turns.value.splice(i, 1, updated)
  else turns.value.push(updated)
}

async function loadSessions() {
  try {
    sessions.value = await listInterviews()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function loadConfirmedAbilities() {
  try {
    const all = await listAbilities()
    confirmedAbilities.value = all.filter((a) => a.confirmed)
  } catch (e) {
    ElMessage.error(e.message)
  }
}

function applyJd(id) {
  const selected = sessions.value.find((s) => s.id === id)
  if (!selected) return
  form.value.target_position = selected.target_position
  form.value.jd_text = selected.jd_text
}

function openSetup() {
  mode.value = 'setup'
  session.value = null
  turns.value = []
  answerText.value = ''
  selectedJdId.value = null
  tasksAdded.value = false
  loadConfirmedAbilities()
}

async function openHistory() {
  mode.value = 'history'
  await loadSessions()
}

async function startInterview() {
  if (!canStart.value) {
    ElMessage.warning('请填写岗位/JD，并确认至少有一条能力证据')
    return
  }
  starting.value = true
  try {
    const created = await createInterview({
      target_position: form.value.target_position.trim(),
      jd_text: form.value.jd_text.trim(),
      focus: form.value.focus,
      question_count: form.value.question_count,
    })
    session.value = created
    turns.value = []
    answerText.value = ''
    mode.value = 'session'
    sessions.value.unshift(created)
    await loadNextQuestion()
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    starting.value = false
  }
}

async function openSession(id) {
  try {
    const detail = await getInterview(id)
    session.value = detail.session
    turns.value = detail.turns
    answerText.value = ''
    selectedWeaknesses.value = []
    tasksAdded.value = false
    if (detail.session.status === 'completed' && detail.session.report) {
      selectedWeaknesses.value = (detail.session.report.weaknesses || []).map((_, i) => i)
      mode.value = 'report'
    } else {
      mode.value = 'session'
      if (!currentMain.value) await loadNextQuestion()
    }
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function loadNextQuestion() {
  if (!session.value) return
  loadingNext.value = true
  try {
    const turn = await nextInterviewQuestion(session.value.id)
    replaceTurn(turn)
    answerText.value = ''
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loadingNext.value = false
  }
}

async function submitAnswer() {
  if (!answerTarget.value || !answerText.value.trim()) return
  answering.value = true
  try {
    const updated = await answerInterviewQuestion(
      session.value.id,
      answerTarget.value.id,
      answerText.value.trim(),
    )
    replaceTurn(updated)
    answerText.value = ''
    ElMessage.success('回答已点评')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    answering.value = false
  }
}

async function askFollowup() {
  if (!currentMain.value || !canFollowup.value) return
  followingUp.value = true
  try {
    const turn = await followupInterviewQuestion(session.value.id, currentMain.value.id)
    replaceTurn(turn)
    answerText.value = ''
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    followingUp.value = false
  }
}

async function nextOrComplete() {
  if (!currentMain.value) {
    await loadNextQuestion()
    return
  }
  if (!canAdvance.value) return
  if (!isLastMain.value) {
    await loadNextQuestion()
    return
  }

  completing.value = true
  try {
    const completed = await completeInterview(session.value.id)
    session.value = completed
    const i = sessions.value.findIndex((s) => s.id === completed.id)
    if (i >= 0) sessions.value.splice(i, 1, completed)
    selectedWeaknesses.value = (completed.report?.weaknesses || []).map((_, i) => i)
    mode.value = 'report'
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    completing.value = false
  }
}

function followupsFor(mainId) {
  return turns.value.filter(
    (t) => t.kind === 'followup' && t.parent_turn_id === mainId,
  )
}

async function addWeaknessesToPlan() {
  if (!selectedWeaknesses.value.length) return
  const weaknesses = session.value.report.weaknesses || []
  const tasks = selectedWeaknesses.value.map((i) => {
    const w = weaknesses[i]
    return {
      title: `补强：${w.title}`.slice(0, 200),
      requirement: `${w.title}：${w.detail}`,
      output: w.suggestion,
      done: false,
    }
  })
  savingTasks.value = true
  try {
    await saveTasks(tasks)
    tasksAdded.value = true
    ElMessage.success(`已将 ${tasks.length} 个薄弱项加入学习计划`)
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    savingTasks.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadSessions(), loadConfirmedAbilities()])
})
</script>

<style scoped>
.interview-view {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 16px 20px;
  gap: 14px;
  overflow: hidden;
}

.module-header,
.session-top,
.panel-heading,
.history-toolbar,
.config-footer,
.question-actions,
.report-footer,
.weakness-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.module-title {
  font-size: 18px;
  font-weight: 700;
  color: #303133;
}

.module-sub,
.session-meta,
.history-meta,
.report-meta,
.privacy-note {
  margin-top: 4px;
  font-size: 12.5px;
  color: #909399;
}

.header-actions,
.session-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.setup-layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  gap: 14px;
}

.recent-panel,
.config-panel,
.history-panel,
.session-panel,
.report-panel {
  min-height: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.recent-panel {
  padding: 14px;
  overflow-y: auto;
}

.config-panel {
  padding: 18px 22px;
  overflow-y: auto;
}

.panel-heading {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 14px;
}

.recent-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.recent-item {
  width: 100%;
  padding: 11px 12px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  text-align: left;
  background: #fafafa;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  cursor: pointer;
}

.recent-item:hover {
  border-color: #a0cfff;
  background: #f5f9ff;
}

.recent-title {
  font-size: 13.5px;
  font-weight: 600;
  color: #303133;
}

.recent-meta,
.recent-date {
  font-size: 12px;
  color: #909399;
}

.choice-group :deep(.el-radio-button__inner) {
  padding-left: 22px;
  padding-right: 22px;
}

.ability-preview {
  padding: 12px 14px;
  background: #f7f9fb;
  border-radius: 6px;
}

.preview-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.ability-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.more-count,
.preview-empty {
  font-size: 12px;
  color: #909399;
}

.config-footer {
  margin-top: 16px;
}

.history-panel,
.report-panel {
  flex: 1;
  padding: 16px 20px;
  overflow-y: auto;
}

.history-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 12px;
}

.history-card {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 15px 16px;
  text-align: left;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  cursor: pointer;
}

.history-card:hover {
  border-color: #a0cfff;
  box-shadow: 0 4px 14px rgba(64, 158, 255, 0.08);
}

.history-main {
  flex: 1;
  min-width: 0;
}

.history-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.history-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.history-summary {
  margin-top: 8px;
  font-size: 12.5px;
  line-height: 1.6;
  color: #606266;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.history-score {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: center;
}

.score-number {
  font-size: 26px;
  font-weight: 700;
  color: #409eff;
}

.score-empty,
.score-caption {
  font-size: 12px;
  color: #909399;
}

.session-panel {
  flex: 1;
  padding: 16px 20px;
  overflow-y: auto;
}

.session-title {
  font-size: 17px;
  font-weight: 700;
  color: #303133;
}

.session-progress {
  margin: 14px 0 10px;
}

.jd-collapse {
  border: none;
}

.jd-text {
  max-height: 220px;
  overflow-y: auto;
  margin: 0;
  padding: 12px;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.7;
  color: #606266;
  background: #f7f8fa;
  border-radius: 6px;
}

.question-area {
  max-width: 980px;
  margin: 8px auto 0;
}

.turn-card {
  padding: 18px 20px;
  background: #fbfcfe;
  border: 1px solid #dfe8f4;
  border-radius: 8px;
  margin-bottom: 12px;
}

.turn-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.evidence-tags {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 5px;
}

.question-text {
  font-size: 16px;
  line-height: 1.75;
  font-weight: 600;
  color: #303133;
}

.answer-block {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px dashed #dcdfe6;
}

.block-label,
.transcript-label {
  margin-bottom: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: #909399;
}

.block-label.good,
.report-card-title.good {
  color: #529b2e;
}

.block-label.bad,
.report-card-title.bad {
  color: #d9534f;
}

.answer-text,
.reference-text {
  font-size: 13.5px;
  line-height: 1.8;
  color: #606266;
  white-space: pre-wrap;
}

.evaluation {
  margin-top: 16px;
  padding: 14px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 7px;
}

.evaluation-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.evaluation-score {
  font-size: 30px;
  font-weight: 700;
}

.score-unit {
  margin-left: 2px;
  font-size: 12px;
  color: #909399;
}

.evaluation-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}

.point-list {
  margin: 0;
  padding-left: 18px;
  color: #606266;
  font-size: 13px;
  line-height: 1.8;
}

.empty-point {
  font-size: 12.5px;
  color: #b1b3b8;
}

.reference-collapse {
  margin-top: 12px;
  border-top: 1px solid #f0f2f5;
  border-bottom: none;
}

.answer-editor {
  padding: 16px 18px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.answer-editor-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 10px;
}

.answer-submit {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  font-size: 12px;
  color: #909399;
}

.question-actions {
  justify-content: flex-end;
  margin-top: 14px;
}

.question-empty,
.module-loading {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.module-loading {
  padding: 20px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.report-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 20px 22px;
  background: linear-gradient(135deg, #f4f9ff, #ffffff);
  border: 1px solid #d9ecff;
  border-radius: 9px;
}

.report-kicker {
  font-size: 16px;
  font-weight: 700;
  color: #303133;
}

.report-summary {
  max-width: 720px;
  margin-top: 10px;
  font-size: 13.5px;
  line-height: 1.8;
  color: #606266;
}

.overall-score {
  flex-shrink: 0;
  width: 118px;
  height: 118px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border: 5px solid #409eff;
  border-radius: 50%;
  background: #fff;
}

.overall-number {
  font-size: 38px;
  font-weight: 700;
  line-height: 1;
}

.overall-label {
  margin-top: 6px;
  font-size: 12px;
  color: #909399;
}

.report-grid {
  display: grid;
  grid-template-columns: 0.85fr 1.15fr;
  gap: 12px;
  margin-top: 12px;
}

.report-card,
.transcript-card {
  padding: 16px 18px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.report-card-title {
  margin-bottom: 12px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.weakness-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.weakness-item {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  font-size: 13px;
  line-height: 1.65;
  color: #303133;
}

.weakness-detail,
.weakness-suggestion {
  display: block;
  margin-top: 2px;
  font-size: 12.5px;
  color: #606266;
}

.weakness-suggestion {
  color: #909399;
}

.weakness-actions {
  justify-content: flex-end;
  margin-top: 14px;
}

.transcript-card {
  margin-top: 12px;
}

.transcript-q {
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.7;
  color: #303133;
}

.transcript-block,
.transcript-eval {
  margin-top: 10px;
  font-size: 13px;
  line-height: 1.75;
  color: #606266;
}

.transcript-block .transcript-label,
.transcript-eval .transcript-label {
  margin-right: 8px;
}

.followup-record {
  margin-top: 14px;
  padding: 12px;
  background: #fafafa;
  border-left: 3px solid #e6a23c;
  border-radius: 4px;
}

.report-footer {
  justify-content: flex-end;
  margin-top: 14px;
}

@media (max-width: 900px) {
  .setup-layout,
  .report-grid {
    grid-template-columns: 1fr;
  }
  .recent-panel {
    max-height: 230px;
  }
  .evaluation-grid {
    grid-template-columns: 1fr;
  }
}
</style>

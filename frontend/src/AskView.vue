<template>
  <div class="ask-view">
    <div class="ask-panel">
      <div class="ask-header">
        <div class="ask-title-wrap">
          <span class="title">笔记问答</span>
          <span class="sub">
            {{ mode === 'ask'
              ? '基于「笔记」分区检索并回答，答案会标注来源。'
              : '根据你的笔记出题，帮助主动回忆和检查掌握情况。' }}
          </span>
        </div>
        <el-radio-group v-model="mode" size="small">
          <el-radio-button label="ask">问答</el-radio-button>
          <el-radio-button label="quiz">回忆自测</el-radio-button>
        </el-radio-group>
      </div>

      <template v-if="mode === 'ask'">
        <div class="ask-input">
          <el-input
            v-model="question"
            type="textarea"
            :rows="3"
            resize="none"
            placeholder="例如：Redis 的持久化方式有哪些？"
            @keyup.ctrl.enter="ask"
          />
          <el-button type="primary" :loading="loading" :disabled="!question.trim()" @click="ask">
            {{ loading ? '思考中…' : '提问' }}
          </el-button>
        </div>

        <div v-if="answer" class="answer-box">
          <div class="answer-text">{{ answer }}</div>
          <div v-if="sources.length" class="sources">
            <div class="sources-title">来源</div>
            <div v-for="(s, i) in sources" :key="i" class="source-item">
              <span class="source-name">{{ s.title }}</span>
              <span class="source-folder">{{ s.folder }}</span>
              <div class="source-snippet">{{ s.snippet }}…</div>
            </div>
          </div>
        </div>
        <el-empty v-else description="输入问题后点「提问」（Ctrl+Enter 也可以）" />
      </template>

      <template v-else>
        <section class="quiz-config">
          <div class="quiz-config-copy">
            <div class="quiz-config-title">今天想回忆什么？</div>
            <div class="quiz-hint">可输入主题或技术关键词；留空时会从全部笔记中随机抽取内容。</div>
          </div>
          <div class="quiz-config-row">
            <el-input
              v-model="quizTopic"
              clearable
              placeholder="例如：Redis 持久化、C++ 智能指针"
              @keyup.enter="startQuiz"
            />
            <el-radio-group v-model="quizCount">
              <el-radio-button :label="3">3 题</el-radio-button>
              <el-radio-button :label="5">5 题</el-radio-button>
            </el-radio-group>
            <el-button type="primary" :loading="generatingQuiz" @click="startQuiz">
              {{ quizQuestions.length ? '重新出题' : '开始回忆' }}
            </el-button>
          </div>
        </section>

        <section v-if="!quizQuestions.length" class="quiz-empty">
          <el-empty description="选择主题后开始，AI 会根据你的笔记逐题提问" />
        </section>

        <section v-else-if="quizComplete" class="quiz-summary">
          <div class="quiz-summary-score">{{ quizAverage }}</div>
          <div class="quiz-summary-label">本轮平均得分</div>
          <div class="quiz-summary-text">
            已完成 {{ quizQuestions.length }} 道回忆题，可以通过下面的记录查看遗漏点。
          </div>
          <div class="quiz-summary-list">
            <div v-for="(q, i) in quizQuestions" :key="i" class="quiz-summary-item">
              <span class="summary-index">{{ i + 1 }}</span>
              <span class="summary-question">{{ q.question }}</span>
              <span class="summary-score">{{ quizGrades[i]?.score ?? '--' }} 分</span>
            </div>
          </div>
          <el-button type="primary" @click="startQuiz">再来一组</el-button>
        </section>

        <section v-else-if="currentQuiz" class="quiz-card">
          <div class="quiz-top">
            <el-tag size="small" type="primary">第 {{ quizIndex + 1 }} / {{ quizQuestions.length }} 题</el-tag>
            <span v-if="currentQuiz.source" class="quiz-source">来源笔记：{{ currentQuiz.source }}</span>
          </div>
          <div class="quiz-question">{{ currentQuiz.question }}</div>

          <template v-if="!currentGrade">
            <el-input
              v-model="quizAnswer"
              type="textarea"
              :rows="6"
              resize="none"
              maxlength="10000"
              show-word-limit
              placeholder="先不要翻笔记，尝试用自己的话回忆并说明关键要点"
              @keyup.ctrl.enter="gradeCurrentQuiz"
            />
            <div class="quiz-submit">
              <span>Ctrl + Enter 提交</span>
              <el-button
                type="primary"
                :loading="gradingQuiz"
                :disabled="!quizAnswer.trim()"
                @click="gradeCurrentQuiz"
              >
                提交回答
              </el-button>
            </div>
          </template>

          <template v-else>
            <div class="quiz-answer-review">
              <div class="quiz-block-label">你的回答</div>
              <div class="quiz-block-text">{{ quizAnswer }}</div>
            </div>
            <div class="quiz-result">
              <div class="quiz-result-head">
                <span class="quiz-score" :style="{ color: scoreColor(currentGrade.score) }">
                  {{ currentGrade.score }}
                </span>
                <span class="quiz-score-unit">分</span>
                <span class="quiz-comment">{{ currentGrade.comment }}</span>
              </div>
              <div class="quiz-result-grid">
                <div>
                  <div class="quiz-block-label good">答对的要点</div>
                  <ul v-if="currentGrade.correct?.length" class="quiz-points">
                    <li v-for="(x, i) in currentGrade.correct" :key="i">{{ x }}</li>
                  </ul>
                  <div v-else class="quiz-empty-point">暂未识别到明确答对点</div>
                </div>
                <div>
                  <div class="quiz-block-label bad">遗漏或需纠正</div>
                  <ul v-if="currentGrade.missing?.length" class="quiz-points">
                    <li v-for="(x, i) in currentGrade.missing" :key="i">{{ x }}</li>
                  </ul>
                  <div v-else class="quiz-empty-point">没有明显遗漏</div>
                </div>
              </div>
              <el-collapse v-if="currentQuiz.reference" class="quiz-reference">
                <el-collapse-item title="查看笔记中的参考答案" name="reference">
                  <div class="quiz-block-text">{{ currentQuiz.reference }}</div>
                </el-collapse-item>
              </el-collapse>
            </div>
            <div class="quiz-next">
              <el-button type="primary" @click="nextQuiz">
                {{ quizIndex === quizQuestions.length - 1 ? '查看本轮结果' : '下一题' }}
              </el-button>
            </div>
          </template>
        </section>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { askQuestion, generateNoteQuiz, gradeNoteQuizAnswer } from './api'

const mode = ref('ask')
const question = ref('')
const answer = ref('')
const sources = ref([])
const loading = ref(false)
const quizTopic = ref('')
const quizCount = ref(3)
const quizQuestions = ref([])
const quizIndex = ref(0)
const quizAnswer = ref('')
const quizGrades = ref([])
const generatingQuiz = ref(false)
const gradingQuiz = ref(false)
const quizComplete = ref(false)

const currentQuiz = computed(() => quizQuestions.value[quizIndex.value] || null)
const currentGrade = computed(() => quizGrades.value[quizIndex.value] || null)
const quizAverage = computed(() => {
  const scores = quizGrades.value.filter((item) => item).map((item) => Number(item.score) || 0)
  return scores.length ? Math.round(scores.reduce((sum, score) => sum + score, 0) / scores.length) : 0
})

async function ask() {
  if (!question.value.trim()) return
  loading.value = true
  answer.value = ''
  sources.value = []
  try {
    const res = await askQuestion(question.value.trim())
    answer.value = res.answer
    sources.value = res.sources || []
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

function scoreColor(score) {
  if (score >= 80) return '#67c23a'
  if (score >= 60) return '#409eff'
  if (score >= 40) return '#e6a23c'
  return '#f56c6c'
}

async function startQuiz() {
  generatingQuiz.value = true
  try {
    const res = await generateNoteQuiz(quizTopic.value.trim(), quizCount.value)
    quizQuestions.value = res.questions || []
    quizIndex.value = 0
    quizAnswer.value = ''
    quizGrades.value = []
    quizComplete.value = false
    if (!quizQuestions.value.length) ElMessage.warning('没有生成题目，请更换主题后重试')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    generatingQuiz.value = false
  }
}

async function gradeCurrentQuiz() {
  if (!currentQuiz.value || !quizAnswer.value.trim()) return
  gradingQuiz.value = true
  try {
    const result = await gradeNoteQuizAnswer(
      currentQuiz.value.question,
      quizAnswer.value.trim(),
      currentQuiz.value.reference || '',
    )
    quizGrades.value[quizIndex.value] = result
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    gradingQuiz.value = false
  }
}

function nextQuiz() {
  if (quizIndex.value >= quizQuestions.value.length - 1) {
    quizComplete.value = true
    return
  }
  quizIndex.value++
  quizAnswer.value = ''
}
</script>

<style scoped>
.ask-view {
  flex: 1;
  min-height: 0;
  padding: 16px 20px;
  overflow-y: auto;
}
.ask-panel {
  max-width: 900px;
  margin: 0 auto;
}
.ask-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 12px;
}
.ask-title-wrap {
  display: flex;
  align-items: baseline;
  gap: 12px;
  min-width: 0;
}
.title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}
.sub {
  font-size: 12px;
  color: #909399;
}
.ask-input {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: flex-end;
}
.answer-box {
  margin-top: 16px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px 18px;
}
.answer-text {
  font-size: 14px;
  line-height: 1.85;
  color: #303133;
  white-space: pre-wrap;
}
.sources {
  margin-top: 16px;
  border-top: 1px dashed #ebeef5;
  padding-top: 12px;
}
.sources-title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}
.source-item {
  font-size: 12.5px;
  color: #606266;
  margin-bottom: 8px;
}
.source-name {
  font-weight: 600;
  color: #303133;
}
.source-folder {
  color: #909399;
  margin-left: 6px;
}
.source-snippet {
  color: #909399;
  margin-top: 2px;
  line-height: 1.6;
}
.quiz-config {
  padding: 16px 18px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}
.quiz-config-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.quiz-hint {
  margin-top: 4px;
  font-size: 12.5px;
  color: #909399;
}
.quiz-config-row {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) auto auto;
  gap: 10px;
  align-items: center;
  margin-top: 14px;
}
.quiz-empty {
  margin-top: 16px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}
.quiz-card,
.quiz-summary {
  margin-top: 16px;
  padding: 18px 20px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}
.quiz-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.quiz-source {
  font-size: 12px;
  color: #909399;
}
.quiz-question {
  margin: 16px 0;
  font-size: 17px;
  line-height: 1.75;
  font-weight: 600;
  color: #303133;
}
.quiz-submit,
.quiz-next {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 10px;
}
.quiz-submit span {
  font-size: 12px;
  color: #909399;
}
.quiz-answer-review {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px dashed #dcdfe6;
}
.quiz-block-label {
  margin-bottom: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: #909399;
}
.quiz-block-label.good {
  color: #529b2e;
}
.quiz-block-label.bad {
  color: #d9534f;
}
.quiz-block-text {
  font-size: 13.5px;
  line-height: 1.8;
  color: #606266;
  white-space: pre-wrap;
}
.quiz-result {
  margin-top: 16px;
  padding: 15px;
  background: #f9fbfd;
  border: 1px solid #ebeef5;
  border-radius: 7px;
}
.quiz-result-head {
  display: flex;
  align-items: baseline;
  gap: 6px;
  margin-bottom: 14px;
}
.quiz-score {
  font-size: 32px;
  font-weight: 700;
  line-height: 1;
}
.quiz-score-unit {
  font-size: 12px;
  color: #909399;
}
.quiz-comment {
  margin-left: 8px;
  font-size: 13px;
  color: #606266;
}
.quiz-result-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}
.quiz-points {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.8;
  color: #606266;
}
.quiz-empty-point {
  font-size: 12.5px;
  color: #b1b3b8;
}
.quiz-reference {
  margin-top: 12px;
  border-top: 1px solid #ebeef5;
  border-bottom: none;
}
.quiz-summary {
  text-align: center;
}
.quiz-summary-score {
  font-size: 46px;
  font-weight: 700;
  color: #409eff;
}
.quiz-summary-label {
  font-size: 13px;
  color: #909399;
}
.quiz-summary-text {
  margin-top: 12px;
  font-size: 13px;
  color: #606266;
}
.quiz-summary-list {
  max-width: 720px;
  margin: 16px auto;
  text-align: left;
}
.quiz-summary-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 10px;
  border-bottom: 1px solid #ebeef5;
  font-size: 13px;
}
.summary-index {
  width: 22px;
  height: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #ecf5ff;
  color: #409eff;
}
.summary-question {
  flex: 1;
  color: #303133;
}
.summary-score {
  color: #909399;
}

@media (max-width: 760px) {
  .ask-header,
  .ask-title-wrap {
    align-items: flex-start;
    flex-direction: column;
  }
  .quiz-config-row,
  .quiz-result-grid {
    grid-template-columns: 1fr;
  }
}
</style>

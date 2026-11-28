<template>
  <div class="dashboard-view">
    <div class="dashboard-header">
      <div>
        <div class="dashboard-title">个人成长数据看板</div>
        <div class="dashboard-sub">汇总材料、能力、学习任务和面试表现，查看当前求职准备进度</div>
      </div>
      <div class="header-meta">
        <span v-if="stats">更新于 {{ formatDateTime(stats.generated_at) }}</span>
        <el-button size="small" :loading="loading" @click="load">刷新</el-button>
      </div>
    </div>

    <el-skeleton v-if="loading && !stats" :rows="9" animated class="dashboard-skeleton" />
    <el-result
      v-else-if="error"
      icon="error"
      title="看板数据加载失败"
      :sub-title="error"
    >
      <template #extra>
        <el-button type="primary" @click="load">重新加载</el-button>
      </template>
    </el-result>

    <template v-else-if="stats">
      <section class="metric-grid">
        <button class="metric-card" @click="go('materials')">
          <span class="metric-label">累计上传材料</span>
          <span class="metric-value">{{ stats.summary.documents }}</span>
          <span class="metric-note">Markdown、文本与成果图片</span>
        </button>
        <button class="metric-card" @click="go('abilities')">
          <span class="metric-label">已确认能力证据</span>
          <span class="metric-value">{{ stats.summary.confirmed_abilities }}</span>
          <span class="metric-note">作为简历、岗位分析和面试依据</span>
        </button>
        <button class="metric-card" @click="go('plan')">
          <span class="metric-label">学习任务完成率</span>
          <span class="metric-value">{{ formatPercent(stats.summary.task_completion_rate) }}</span>
          <span class="metric-note">
            已完成 {{ stats.summary.task_done }} / {{ stats.summary.task_total }}
          </span>
        </button>
        <button class="metric-card" @click="go('interview')">
          <span class="metric-label">面试自测</span>
          <span class="metric-value">{{ stats.summary.interview_total }}<small> 次</small></span>
          <span class="metric-note">
            {{ stats.summary.interview_average_score === null
              ? '暂无已完成复盘'
              : `平均 ${stats.summary.interview_average_score} 分` }}
          </span>
        </button>
      </section>

      <section class="dashboard-grid middle-grid">
        <article class="dashboard-card chart-card">
          <div class="card-heading">
            <div>
              <div class="card-title">能力维度分布</div>
              <div class="card-sub">根据已确认能力名称和描述进行多维度归类</div>
            </div>
            <el-tag v-if="hasRadar" size="small" effect="plain">
              覆盖 {{ stats.ability_radar.matched_abilities }} / {{ stats.ability_radar.total_abilities }} 条
            </el-tag>
          </div>
          <div v-if="hasRadar" ref="radarRef" class="chart chart-radar"></div>
          <el-empty v-else description="确认能力证据后，这里会展示能力分布" :image-size="62">
            <el-button size="small" type="primary" plain @click="go('abilities')">去确认能力</el-button>
          </el-empty>
        </article>

        <article class="dashboard-card chart-card">
          <div class="card-heading">
            <div>
              <div class="card-title">学习计划进度</div>
              <div class="card-sub">当前所有学习任务的状态构成</div>
            </div>
            <span v-if="hasTasks" class="card-total">{{ stats.task_progress.total }} 项</span>
          </div>
          <div v-if="hasTasks" ref="pieRef" class="chart chart-pie"></div>
          <el-empty v-else description="保存学习计划后，这里会展示任务进度" :image-size="62">
            <el-button size="small" type="primary" plain @click="go('plan')">查看学习计划</el-button>
          </el-empty>
        </article>
      </section>

      <section class="dashboard-grid bottom-grid">
        <article class="dashboard-card chart-card">
          <div class="card-heading">
            <div>
              <div class="card-title">面试得分趋势</div>
              <div class="card-sub">展示已完成面试自测的综合得分</div>
            </div>
            <el-button v-if="hasTrend" size="small" text @click="go('interview')">查看面试记录</el-button>
          </div>
          <div v-if="hasTrend" ref="lineRef" class="chart chart-line"></div>
          <el-empty v-else description="完成一次面试复盘后，这里会展示得分趋势" :image-size="62">
            <el-button size="small" type="primary" plain @click="go('interview')">开始面试自测</el-button>
          </el-empty>
        </article>

        <article class="dashboard-card pending-card">
          <div class="card-heading">
            <div>
              <div class="card-title">最近待完成任务</div>
              <div class="card-sub">优先展示高优先级和较新的学习任务</div>
            </div>
            <el-button size="small" text @click="go('plan')">全部任务</el-button>
          </div>
          <div v-if="stats.pending_tasks.length" class="pending-list">
            <button
              v-for="task in stats.pending_tasks"
              :key="task.id"
              class="pending-item"
              @click="go('plan')"
            >
              <span class="pending-dot" :class="`priority-${task.priority}`"></span>
              <span class="pending-main">
                <span class="pending-title">{{ task.title }}</span>
                <span class="pending-req">{{ task.requirement || '暂无对应差距项' }}</span>
              </span>
              <el-tag size="small" :type="statusTag(task.status)">{{ statusLabel(task.status) }}</el-tag>
            </button>
          </div>
          <el-empty v-else description="当前没有待完成的学习任务" :image-size="54" />
        </article>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, PieChart, RadarChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { getDashboardStats } from './api'

echarts.use([
  RadarChart,
  PieChart,
  LineChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
])

const emit = defineEmits(['navigate'])
const stats = ref(null)
const loading = ref(false)
const error = ref('')
const radarRef = ref(null)
const pieRef = ref(null)
const lineRef = ref(null)
let radarChart = null
let pieChart = null
let lineChart = null
let resizeObserver = null

const hasRadar = computed(
  () => stats.value?.ability_radar?.values?.some((value) => value > 0),
)
const hasTasks = computed(() => (stats.value?.task_progress?.total || 0) > 0)
const hasTrend = computed(() => (stats.value?.interview_trend?.length || 0) > 0)

function go(view) {
  emit('navigate', view)
}

function formatPercent(value) {
  return `${Number(value || 0).toFixed(1)}%`
}

function formatDateTime(value) {
  return value ? String(value).replace('T', ' ').slice(0, 16) : '—'
}

function statusLabel(status) {
  return { todo: '待开始', doing: '进行中', done: '已完成' }[status] || status
}

function statusTag(status) {
  return { todo: 'info', doing: 'primary', done: 'success' }[status] || 'info'
}

function disposeChart(chart) {
  if (chart) chart.dispose()
}

function renderRadar() {
  if (!hasRadar.value || !radarRef.value) {
    disposeChart(radarChart)
    radarChart = null
    return
  }
  radarChart = echarts.getInstanceByDom(radarRef.value) || echarts.init(radarRef.value)
  const radar = stats.value.ability_radar
  const maxValue = Math.max(5, ...radar.values)
  radarChart.setOption({
    color: ['#409eff'],
    tooltip: { trigger: 'item' },
    radar: {
      center: ['50%', '52%'],
      radius: '68%',
      splitNumber: 4,
      indicator: radar.categories.map((name) => ({
        name,
        max: Math.ceil(maxValue * 1.2),
      })),
      axisName: { color: '#606266', fontSize: 12 },
      splitLine: { lineStyle: { color: '#e4e7ed' } },
      splitArea: {
        areaStyle: { color: ['#fbfdff', '#f5f9ff'] },
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
    },
    series: [
      {
        name: '能力覆盖',
        type: 'radar',
        symbolSize: 5,
        lineStyle: { width: 2 },
        areaStyle: { opacity: 0.24 },
        data: [{ value: radar.values, name: '已确认能力' }],
      },
    ],
  })
}

function renderPie() {
  if (!hasTasks.value || !pieRef.value) {
    disposeChart(pieChart)
    pieChart = null
    return
  }
  pieChart = echarts.getInstanceByDom(pieRef.value) || echarts.init(pieRef.value)
  const progress = stats.value.task_progress
  pieChart.setOption({
    color: ['#67c23a', '#409eff', '#c0c4cc'],
    tooltip: { trigger: 'item', formatter: '{b}：{c} 项（{d}%）' },
    legend: {
      bottom: 4,
      left: 'center',
      itemWidth: 10,
      itemHeight: 10,
      textStyle: { color: '#606266', fontSize: 12 },
    },
    series: [
      {
        type: 'pie',
        radius: ['48%', '70%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        label: { formatter: '{c} 项', color: '#606266', fontSize: 12 },
        labelLine: { length: 10, length2: 8 },
        data: [
          { value: progress.done, name: '已完成' },
          { value: progress.doing, name: '进行中' },
          { value: progress.todo, name: '待开始' },
        ],
      },
    ],
  })
}

function renderLine() {
  if (!hasTrend.value || !lineRef.value) {
    disposeChart(lineChart)
    lineChart = null
    return
  }
  lineChart = echarts.getInstanceByDom(lineRef.value) || echarts.init(lineRef.value)
  const trend = stats.value.interview_trend
  lineChart.setOption({
    color: ['#409eff'],
    tooltip: {
      trigger: 'axis',
      formatter: (items) => {
        const point = trend[items[0].dataIndex]
        return `${point.date}<br/>${point.target_position}<br/>综合得分：${point.score}`
      },
    },
    grid: { left: 40, right: 24, top: 24, bottom: 36 },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: trend.map((item) => item.date.slice(5)),
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: { color: '#909399' },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      splitLine: { lineStyle: { color: '#f0f2f5' } },
      axisLabel: { color: '#909399' },
    },
    series: [
      {
        name: '综合得分',
        type: 'line',
        smooth: true,
        symbolSize: 7,
        lineStyle: { width: 3 },
        areaStyle: { opacity: 0.12 },
        data: trend.map((item) => item.score),
      },
    ],
  })
}

function renderCharts() {
  renderRadar()
  renderPie()
  renderLine()
}

function setupResizeObserver() {
  resizeObserver?.disconnect()
  if (typeof ResizeObserver === 'undefined') return
  resizeObserver = new ResizeObserver(() => {
    radarChart?.resize()
    pieChart?.resize()
    lineChart?.resize()
  })
  ;[radarRef.value, pieRef.value, lineRef.value].forEach((element) => {
    if (element) resizeObserver.observe(element)
  })
}

function handleWindowResize() {
  radarChart?.resize()
  pieChart?.resize()
  lineChart?.resize()
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    stats.value = await getDashboardStats()
    await nextTick()
    renderCharts()
    setupResizeObserver()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  load()
  window.addEventListener('resize', handleWindowResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleWindowResize)
  resizeObserver?.disconnect()
  disposeChart(radarChart)
  disposeChart(pieChart)
  disposeChart(lineChart)
})
</script>

<style scoped>
.dashboard-view {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 18px 22px 24px;
}

.dashboard-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 16px;
}

.dashboard-title {
  font-size: 20px;
  font-weight: 700;
  color: #303133;
}

.dashboard-sub {
  margin-top: 5px;
  font-size: 13px;
  color: #909399;
}

.header-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: #909399;
}

.dashboard-skeleton {
  padding: 20px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.metric-card {
  min-height: 124px;
  padding: 17px 18px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  text-align: left;
  background: linear-gradient(145deg, #ffffff, #f8fbff);
  border: 1px solid #dfe8f4;
  border-radius: 9px;
  cursor: pointer;
  transition: transform 0.18s, box-shadow 0.18s, border-color 0.18s;
}

.metric-card:hover {
  transform: translateY(-2px);
  border-color: #a0cfff;
  box-shadow: 0 7px 20px rgba(64, 158, 255, 0.1);
}

.metric-label {
  font-size: 13px;
  color: #606266;
}

.metric-value {
  margin-top: 8px;
  font-size: 32px;
  line-height: 1;
  font-weight: 700;
  color: #1f5f99;
}

.metric-value small {
  font-size: 13px;
  font-weight: 500;
  color: #909399;
}

.metric-note {
  margin-top: auto;
  padding-top: 10px;
  font-size: 12px;
  color: #909399;
}

.dashboard-grid {
  display: grid;
  gap: 14px;
  margin-top: 14px;
}

.middle-grid {
  grid-template-columns: 1.2fr 0.8fr;
}

.bottom-grid {
  grid-template-columns: 1.25fr 0.75fr;
}

.dashboard-card {
  min-width: 0;
  min-height: 350px;
  padding: 16px 18px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 9px;
}

.bottom-grid .dashboard-card {
  min-height: 330px;
}

.card-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.card-sub {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
}

.card-total {
  font-size: 13px;
  color: #409eff;
}

.chart {
  width: 100%;
  height: 285px;
}

.chart-pie,
.chart-line {
  height: 280px;
}

.pending-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 14px;
}

.pending-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 11px;
  text-align: left;
  background: #fafbfd;
  border: 1px solid #ebeef5;
  border-radius: 7px;
  cursor: pointer;
}

.pending-item:hover {
  background: #f5f9ff;
  border-color: #c6e2ff;
}

.pending-dot {
  width: 8px;
  height: 8px;
  flex-shrink: 0;
  border-radius: 50%;
  background: #c0c4cc;
}

.pending-dot.priority-high {
  background: #f56c6c;
}

.pending-dot.priority-medium {
  background: #e6a23c;
}

.pending-dot.priority-low {
  background: #909399;
}

.pending-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.pending-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}

.pending-req {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: #909399;
}

@media (max-width: 1150px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .middle-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 680px) {
  .dashboard-view {
    padding: 14px;
  }
  .dashboard-header {
    flex-direction: column;
  }
  .metric-grid {
    grid-template-columns: 1fr;
  }
  .metric-card {
    min-height: 108px;
  }
}
</style>

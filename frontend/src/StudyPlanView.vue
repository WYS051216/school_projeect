<template>
  <div class="plan-view">
    <div class="plan-toolbar">
      <div class="toolbar-left">
        <span class="title">学习计划</span>
        <span class="subtitle">长期任务追踪看板，可管理任务状态、优先级和完成进度</span>
      </div>
      <div class="toolbar-right">
        <span class="progress" v-if="tasks.length">
          已完成 {{ doneCount }} / {{ tasks.length }}
        </span>
        <el-button size="small" @click="load">刷新</el-button>
      </div>
    </div>

    <el-empty
      v-if="!tasks.length"
      description="还没有学习任务，去「岗位分析」生成并保存专属学习计划"
    />

    <div v-else class="task-list">
      <div v-for="t in tasks" :key="t.id" class="task-card" :class="{ done: t.done }">
        <el-checkbox :model-value="t.done" class="task-check" @change="(val) => setDone(t, val)" />
        <div class="task-main">
          <div class="task-title">{{ t.title }}</div>
          <div class="task-meta"><span class="meta-label">对应差距项：</span>{{ t.requirement }}</div>
          <div class="task-meta"><span class="meta-label">预期产出：</span>{{ t.output }}</div>
        </div>
        <div class="task-actions">
          <el-select
            class="task-status-select"
            :model-value="statusOf(t)"
            size="small"
            @change="(value) => setStatus(t, value)"
          >
            <el-option label="待开始" value="todo" />
            <el-option label="进行中" value="doing" />
            <el-option label="已完成" value="done" />
          </el-select>
          <el-select
            class="task-priority-select"
            :model-value="t.priority || 'medium'"
            size="small"
            @change="(value) => setPriority(t, value)"
          >
            <el-option label="高优先级" value="high" />
            <el-option label="中优先级" value="medium" />
            <el-option label="低优先级" value="low" />
          </el-select>
          <el-button size="small" type="danger" @click="remove(t)">删除</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { deleteTask, listTasks, updateTask } from './api'

const tasks = ref([])

const doneCount = computed(() => tasks.value.filter((t) => t.done).length)

async function load() {
  try {
    tasks.value = await listTasks()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function setDone(t, val) {
  const prev = t.done
  const prevStatus = statusOf(t)
  t.done = val
  t.status = val ? 'done' : 'todo'
  try {
    const updated = await updateTask(t.id, { done: val })
    Object.assign(t, updated)
  } catch (e) {
    t.done = prev
    t.status = prevStatus
    ElMessage.error(e.message)
  }
}

function statusOf(task) {
  return task.status || (task.done ? 'done' : 'todo')
}

async function setStatus(task, status) {
  const previous = { status: statusOf(task), done: task.done }
  task.status = status
  task.done = status === 'done'
  try {
    const updated = await updateTask(task.id, { status })
    Object.assign(task, updated)
  } catch (e) {
    Object.assign(task, previous)
    ElMessage.error(e.message)
  }
}

async function setPriority(task, priority) {
  const previous = task.priority
  task.priority = priority
  try {
    const updated = await updateTask(task.id, { priority })
    Object.assign(task, updated)
  } catch (e) {
    task.priority = previous
    ElMessage.error(e.message)
  }
}

async function remove(t) {
  try {
    await ElMessageBox.confirm(`删除任务「${t.title}」？`, '确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await deleteTask(t.id)
    ElMessage.success('已删除')
    await load()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

onMounted(load)
</script>

<style scoped>
.plan-view {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 16px 20px;
}
.plan-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.toolbar-left {
  display: flex;
  align-items: baseline;
  gap: 12px;
}
.title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}
.subtitle {
  font-size: 12px;
  color: #909399;
}
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.progress {
  font-size: 13px;
  color: #409eff;
}
.task-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.task-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 12px 16px;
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
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.task-meta {
  font-size: 13px;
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
  align-items: center;
  gap: 8px;
}
.task-status-select {
  width: 92px;
}
.task-priority-select {
  width: 105px;
}
</style>

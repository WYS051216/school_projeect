<template>
  <div class="settings-view">
    <div class="settings-panel">
      <div class="panel-title">设置</div>

      <div class="row">
        <div class="row-main">
          <div class="row-label">允许调用外部 AI 服务</div>
          <div class="row-desc">
            开启后，抽取能力、差距分析、简历与学习计划生成会把相关材料文本发送给大模型服务（DeepSeek）。
            关闭后，系统不再向模型服务发送任何资料，仅材料管理、编辑等本地功能可用。
          </div>
        </div>
        <el-switch v-model="aiEnabled" :loading="savingSettings" @change="saveSettings" />
      </div>

      <el-divider />

      <div class="key-section">
        <div class="key-heading">
          <div>
            <div class="row-label">DeepSeek API Key</div>
            <div class="row-desc">
              填写你自己的密钥后，岗位分析、能力抽取、面试自测、简历和笔记问答都会优先使用你的额度。
              密钥保存在本机后端数据库中，不会通过接口回显，也不会包含在资料导出中。
            </div>
          </div>
          <el-tag :type="status.api_key_configured ? 'success' : 'warning'" size="small">
            {{ status.api_key_configured ? `已配置 · ${keySourceText(status.api_key_source)}` : '未配置' }}
          </el-tag>
        </div>
        <div class="key-input-row">
          <el-input
            v-model="apiKeyInput"
            type="password"
            show-password
            clearable
            autocomplete="off"
            placeholder="粘贴 sk- 开头的 DeepSeek API Key"
            @keyup.enter="saveApiKey"
          />
          <el-button type="primary" :loading="savingKey" :disabled="!apiKeyInput.trim()" @click="saveApiKey">
            {{ status.api_key_configured ? '替换密钥' : '保存密钥' }}
          </el-button>
          <el-button v-if="status.api_key_configured" :loading="clearingKey" @click="clearApiKey">
            删除
          </el-button>
        </div>
        <div class="key-tip">保存后可点击下方“测试模型”确认密钥有效。请勿在公共电脑上保存个人密钥。</div>
      </div>

      <el-divider />

      <div class="row">
        <div class="row-main">
          <div class="row-label">导出全部资料</div>
          <div class="row-desc">把笔记、能力证据、学习任务、面试记录和简历信息导出为一个 JSON 文件，便于备份。</div>
        </div>
        <el-button :loading="exporting" @click="doExport">导出</el-button>
      </div>

      <el-divider />

      <div class="row">
        <div class="row-main">
          <div class="row-label danger">清空所有资料</div>
          <div class="row-desc">删除全部文件夹、文档、能力证据、学习任务、面试记录和简历信息，不可恢复。设置项会保留。</div>
        </div>
        <el-button type="danger" :loading="clearing" @click="doClear">清空</el-button>
      </div>

      <el-divider />

      <div class="row">
        <div class="row-main">
          <div class="row-label">运行状态</div>
          <div class="row-desc">
            模型：{{ status.model || '—' }} ｜ 密钥：{{ status.api_key_configured ? '已配置' : '未配置' }}
            ｜ 数据库：{{ status.db_ok ? '正常' : '异常' }} ｜ AI 授权：{{ status.ai_enabled ? '开启' : '关闭' }}
          </div>
          <div class="row-desc" v-if="status.counts">
            数据：文件夹 {{ status.counts.folders }} ／ 文档 {{ status.counts.documents }} ／
            能力 {{ status.counts.abilities }} ／ 学习任务 {{ status.counts.study_tasks }} ／
            面试 {{ status.counts.interviews ?? 0 }} ／ 岗位分析 {{ status.counts.gap_analyses ?? 0 }}
          </div>
          <div v-if="status.recent_errors && status.recent_errors.length" class="errors">
            <div class="errors-title">最近错误（仅记录路径与状态码）</div>
            <div v-for="(e, i) in status.recent_errors" :key="i" class="error-line">
              {{ e.time }} · {{ e.path }} · {{ e.status }}
            </div>
          </div>
        </div>
        <div class="actions">
          <el-button size="small" @click="loadStatus">刷新</el-button>
          <el-button size="small" type="primary" :loading="testing" @click="doTest">测试模型</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  deleteAllData,
  exportAllData,
  getSettings,
  getSystemStatus,
  testModel,
  updateSettings,
} from './api'

const aiEnabled = ref(true)
const savingSettings = ref(false)
const exporting = ref(false)
const clearing = ref(false)
const status = ref({})
const testing = ref(false)
const apiKeyInput = ref('')
const savingKey = ref(false)
const clearingKey = ref(false)

function keySourceText(source) {
  return { user: '用户密钥', env: '环境变量' }[source] || '未知来源'
}

async function load() {
  try {
    const s = await getSettings()
    aiEnabled.value = s.ai_enabled
  } catch (e) {
    ElMessage.error(e.message)
  }
  loadStatus()
}

async function loadStatus() {
  try {
    status.value = await getSystemStatus()
    aiEnabled.value = status.value.ai_enabled
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function doTest() {
  testing.value = true
  try {
    const r = await testModel()
    ElMessage.success(`模型连接正常：${r.reply || 'ok'}`)
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    testing.value = false
  }
}

async function saveSettings(val) {
  savingSettings.value = true
  try {
    await updateSettings({ ai_enabled: val })
    ElMessage.success(val ? '已开启 AI 授权' : '已关闭 AI 授权，系统不再发送资料')
    loadStatus()
  } catch (e) {
    aiEnabled.value = !val
    ElMessage.error(e.message)
  } finally {
    savingSettings.value = false
  }
}

async function saveApiKey() {
  const apiKey = apiKeyInput.value.trim()
  if (!apiKey) return
  savingKey.value = true
  try {
    const settings = await updateSettings({ api_key: apiKey })
    apiKeyInput.value = ''
    status.value = {
      ...status.value,
      api_key_configured: settings.api_key_configured,
      api_key_source: settings.api_key_source,
    }
    ElMessage.success('API Key 已保存，整个网站的 AI 功能将使用该密钥')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    savingKey.value = false
  }
}

async function clearApiKey() {
  try {
    await ElMessageBox.confirm(
      '删除后将不再使用当前用户密钥；如果后端环境变量中配置了备用密钥，会回退到环境变量。',
      '删除 API Key',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  clearingKey.value = true
  try {
    const settings = await updateSettings({ clear_api_key: true })
    status.value = {
      ...status.value,
      api_key_configured: settings.api_key_configured,
      api_key_source: settings.api_key_source,
    }
    ElMessage.success('用户 API Key 已删除')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    clearingKey.value = false
  }
}

async function doExport() {
  exporting.value = true
  try {
    const data = await exportAllData()
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `职迹资料-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('已导出')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    exporting.value = false
  }
}

async function doClear() {
  try {
    await ElMessageBox.prompt('此操作不可恢复。请输入「删除」以确认：', '清空所有资料', {
      type: 'warning',
      inputPattern: /^删除$/,
      inputErrorMessage: '请输入「删除」',
      confirmButtonText: '确认清空',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  clearing.value = true
  try {
    await deleteAllData()
    ElMessage.success('已清空所有资料')
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    clearing.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.settings-view {
  flex: 1;
  min-height: 0;
  padding: 16px 20px;
  overflow-y: auto;
}
.settings-panel {
  max-width: 760px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px 20px;
}
.panel-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 8px 0;
}
.row-main {
  flex: 1;
  min-width: 0;
}
.row-label {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.row-label.danger {
  color: #f56c6c;
}
.row-desc {
  font-size: 12.5px;
  color: #909399;
  line-height: 1.7;
  margin-top: 4px;
}
.key-section {
  padding: 8px 0;
}
.key-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
}
.key-input-row {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}
.key-tip {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}
.actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}
.errors {
  margin-top: 8px;
  padding: 8px 10px;
  background: #fef0f0;
  border-radius: 4px;
}
.errors-title {
  font-size: 12px;
  color: #f56c6c;
  margin-bottom: 4px;
}
.error-line {
  font-size: 12px;
  color: #909399;
  line-height: 1.6;
}
</style>

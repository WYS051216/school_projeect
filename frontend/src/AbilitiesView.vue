<template>
  <div class="abilities-view">
    <div class="abilities-toolbar">
      <div class="toolbar-left">
        <span class="title">能力证据</span>
        <el-checkbox
          :model-value="allSelected"
          :indeterminate="someSelected && !allSelected"
          @change="toggleAll"
        >全选</el-checkbox>
      </div>
      <div class="toolbar-right">
        <el-radio-group v-model="filter" size="small">
          <el-radio-button label="all">全部</el-radio-button>
          <el-radio-button label="skill">技能</el-radio-button>
          <el-radio-button label="project">项目</el-radio-button>
          <el-radio-button label="achievement">成果</el-radio-button>
        </el-radio-group>
        <el-button size="small" type="success" :disabled="!selectedIds.length" @click="batchConfirm">
          批量确认{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
        </el-button>
        <el-button size="small" type="danger" :disabled="!selectedIds.length" @click="batchRemove">
          批量删除{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
        </el-button>
        <el-button size="small" type="primary" :disabled="!selectedIds.length" @click="openGenerate">
          写进简历{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
        </el-button>
        <el-button size="small" type="primary" plain :disabled="!selectedIds.length" @click="openFullResume">
          完整简历{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
        </el-button>
        <el-button size="small" @click="addAbility">＋ 手动添加</el-button>
        <el-button size="small" @click="load">刷新</el-button>
      </div>
    </div>

    <el-empty
      v-if="!filtered.length"
      description="还没有能力证据，去「材料管理」勾选文档后点「AI 抽取能力」"
    />

    <div class="ability-list">
      <div v-for="a in filtered" :key="a.id" class="ability-card" :class="a.confirmed ? 'is-confirmed' : 'is-pending'">
        <el-checkbox
          class="ability-check"
          :model-value="selectedIds.includes(a.id)"
          @change="toggleSelect(a.id)"
        />
        <el-tag :type="kindTag(a.kind)" size="small" class="kind-tag">{{ kindLabel(a.kind) }}</el-tag>
        <div class="ability-main">
          <div class="ability-name">{{ a.name }}</div>
          <div class="ability-desc">{{ a.description }}</div>
          <div v-if="a.source" class="ability-source">来源：{{ a.source }}</div>
        </div>
        <div class="ability-actions">
          <el-tag v-if="a.confirmed" type="success" size="small">已确认</el-tag>
          <el-button size="small" @click="confirm(a)">{{ a.confirmed ? '取消确认' : '确认' }}</el-button>
          <el-button size="small" @click="edit(a)">编辑</el-button>
          <el-button size="small" type="danger" @click="remove(a)">删除</el-button>
        </div>
      </div>
    </div>

    <el-dialog v-model="editVisible" :title="editForm.id ? '编辑能力证据' : '手动添加能力证据'" width="500px">
      <el-form label-width="60px" @submit.prevent>
        <el-form-item label="类型">
          <el-select v-model="editForm.kind" style="width: 100%">
            <el-option label="技能" value="skill" />
            <el-option label="项目" value="project" />
            <el-option label="成果" value="achievement" />
          </el-select>
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="editForm.description" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="来源">
          <el-input v-model="editForm.source" placeholder="可选，如某篇文档标题" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="generateVisible" title="写进简历 · 专业技能栏目" width="640px">
      <el-form label-width="80px" @submit.prevent>
        <el-form-item label="目标岗位">
          <el-input
            v-model="targetPosition"
            placeholder="例如：C++ 后端开发工程师"
            clearable
            @keyup.enter.prevent="doGenerate"
          />
        </el-form-item>
      </el-form>
      <div v-if="generating" class="generate-loading">AI 正在生成，请稍候…</div>
      <template v-if="resumeText">
        <div class="resume-box">
          <div class="resume-text" v-html="resumeHtml"></div>
        </div>
        <div class="resume-actions">
          <el-button size="small" @click="copyResume">复制结果</el-button>
          <el-button size="small" @click="regenerate">重新生成</el-button>
        </div>
      </template>
      <template #footer>
        <el-button @click="generateVisible = false">关闭</el-button>
        <el-button type="primary" :loading="generating" @click="doGenerate">
          {{ resumeText ? '重新生成' : '生成技能栏目' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="fullResumeVisible" title="生成完整简历" width="760px">
      <el-form label-width="80px" @submit.prevent>
        <el-row :gutter="12">
          <el-col :span="12"><el-form-item label="姓名"><el-input v-model="fullResume.name" placeholder="你的姓名" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="电话"><el-input v-model="fullResume.phone" placeholder="手机号" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="邮箱"><el-input v-model="fullResume.email" placeholder="邮箱" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="籍贯"><el-input v-model="fullResume.native" placeholder="如 广东省深圳市" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="出生年月"><el-input v-model="fullResume.birth" placeholder="如 2004年3月" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="求职意向"><el-input v-model="fullResume.targetPosition" placeholder="如 C++ 后端开发工程师" clearable @keyup.enter.prevent="doGenerateFull" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="学校"><el-input v-model="fullResume.eduSchool" placeholder="毕业院校" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="专业"><el-input v-model="fullResume.eduMajor" placeholder="所学专业" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="就读时间"><el-input v-model="fullResume.eduTime" placeholder="如 2022.09-2026.06" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="GPA"><el-input v-model="fullResume.eduGpa" placeholder="如 3.6（专业前10%）" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="主修课程"><el-input v-model="fullResume.eduCourses" type="textarea" :rows="2" placeholder="如 数据结构、操作系统、计算机网络、数据库原理……" /></el-form-item></el-col>
          <el-col :span="24">
            <el-form-item label="照片">
              <div class="photo-row">
                <img v-if="fullResume.photo" :src="fullResume.photo" class="photo-preview" alt="照片" />
                <div v-else class="photo-empty">未上传</div>
                <el-button size="small" @click="pickPhoto">{{ fullResume.photo ? '更换' : '上传照片' }}</el-button>
                <el-button v-if="fullResume.photo" size="small" @click="removePhoto">移除</el-button>
                <input ref="photoInput" type="file" accept="image/*" style="display: none" @change="onPhotoChange" />
              </div>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <div v-if="generatingFull" class="generate-loading">AI 正在生成简历内容，请稍候…</div>

      <el-collapse v-if="fullResumeData" class="edit-collapse">
        <el-collapse-item title="编辑生成内容（修改后预览和导出的 PDF 会同步更新）" name="edit">
          <div class="edit-block">
            <div class="edit-label">专业技能</div>
            <div v-for="(s, i) in fullResumeData.skills" :key="'s' + i" class="edit-line">
              <el-input v-model="fullResumeData.skills[i]" size="small" />
              <el-button size="small" text type="danger" @click="fullResumeData.skills.splice(i, 1)">删</el-button>
            </div>
            <el-button size="small" @click="fullResumeData.skills.push('')">＋ 添加技能</el-button>
          </div>

          <div class="edit-block">
            <div class="edit-label">项目经历</div>
            <div v-for="(p, i) in fullResumeData.projects" :key="'p' + i" class="edit-project">
              <div class="edit-line3">
                <el-input v-model="p.time" size="small" placeholder="时间" />
                <el-input v-model="p.name" size="small" placeholder="项目名称" />
                <el-input v-model="p.role" size="small" placeholder="角色" />
              </div>
              <el-input
                :model-value="(p.bullets || []).join('\n')"
                type="textarea"
                :rows="3"
                size="small"
                placeholder="每行一条要点"
                @update:model-value="(v) => (p.bullets = splitLines(v))"
              />
              <el-button size="small" text type="danger" @click="fullResumeData.projects.splice(i, 1)">删除该项目</el-button>
            </div>
            <el-button size="small" @click="addProject">＋ 添加项目</el-button>
          </div>

          <div class="edit-block">
            <div class="edit-label">荣誉与成果（每行一条）</div>
            <el-input
              :model-value="(fullResumeData.achievements || []).join('\n')"
              type="textarea"
              :rows="3"
              size="small"
              @update:model-value="(v) => (fullResumeData.achievements = splitLines(v))"
            />
          </div>

          <div class="edit-block">
            <div class="edit-label">自我评价</div>
            <el-input v-model="fullResumeData.self_eval" type="textarea" :rows="3" size="small" />
          </div>
        </el-collapse-item>
      </el-collapse>

      <div v-if="resumePreviewHtml" class="resume-preview">
        <iframe ref="resumeFrameRef" class="resume-frame" :srcdoc="resumePreviewHtml" title="简历预览"></iframe>
      </div>
      <template #footer>
        <el-button @click="saveProfile">保存我的信息</el-button>
        <el-button @click="fullResumeVisible = false">关闭</el-button>
        <el-button v-if="resumePreviewHtml" type="success" @click="exportPdf">导出 PDF</el-button>
        <el-button type="primary" :loading="generatingFull" @click="doGenerateFull">
          {{ resumePreviewHtml ? '重新生成' : '生成完整简历' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import { buildResumeHtml } from './resumeTemplate'
import {
  batchConfirmAbilities,
  batchDeleteAbilities,
  createAbility,
  deleteAbility,
  generateFullResume,
  generateResumeSkills,
  getResumeProfile,
  listAbilities,
  saveResumeProfile,
  updateAbility,
} from './api'

const abilities = ref([])
const filter = ref('all')
const selectedIds = ref([])
const editVisible = ref(false)
const editForm = ref({ id: null, kind: 'skill', name: '', description: '', source: '' })
const generateVisible = ref(false)
const targetPosition = ref('')
const resumeText = ref('')
const generating = ref(false)
const resumeHtml = computed(() => marked.parse(resumeText.value || '', { breaks: true }))
const fullResumeVisible = ref(false)
const fullResume = ref({
  name: '', phone: '', email: '', native: '', birth: '', targetPosition: '',
  eduTime: '', eduSchool: '', eduMajor: '', eduGpa: '', eduCourses: '', photo: '',
})
const photoInput = ref(null)
const fullResumeData = ref(null)
const generatingFull = ref(false)
const resumeFrameRef = ref(null)
const resumePreviewHtml = computed(() => {
  if (!fullResumeData.value) return ''
  const d = fullResume.value
  return buildResumeHtml({
    name: d.name, jobIntent: d.targetPosition, native: d.native, birth: d.birth,
    phone: d.phone, email: d.email, school: d.eduSchool, photo: d.photo,
    eduTime: d.eduTime, eduMajor: d.eduMajor, eduGpa: d.eduGpa, eduCourses: d.eduCourses,
    skills: fullResumeData.value.skills,
    projects: fullResumeData.value.projects,
    achievements: fullResumeData.value.achievements,
    selfEval: fullResumeData.value.self_eval,
  })
})

const filtered = computed(() =>
  filter.value === 'all' ? abilities.value : abilities.value.filter((a) => a.kind === filter.value),
)

const allSelected = computed(() => {
  const ids = filtered.value.map((a) => a.id)
  return ids.length > 0 && ids.every((id) => selectedIds.value.includes(id))
})

const someSelected = computed(() => filtered.value.some((a) => selectedIds.value.includes(a.id)))

function kindLabel(kind) {
  return { skill: '技能', project: '项目', achievement: '成果' }[kind] || kind
}
function kindTag(kind) {
  return { skill: '', project: 'warning', achievement: 'success' }[kind] || ''
}

async function load() {
  try {
    abilities.value = await listAbilities()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

function toggleSelect(id) {
  const i = selectedIds.value.indexOf(id)
  if (i >= 0) selectedIds.value.splice(i, 1)
  else selectedIds.value.push(id)
}

function toggleAll(val) {
  const ids = filtered.value.map((a) => a.id)
  if (val) {
    const set = new Set(selectedIds.value)
    ids.forEach((id) => set.add(id))
    selectedIds.value = Array.from(set)
  } else {
    selectedIds.value = selectedIds.value.filter((id) => !ids.includes(id))
  }
}

async function batchRemove() {
  if (!selectedIds.value.length) return
  try {
    await ElMessageBox.confirm(`删除选中的 ${selectedIds.value.length} 条能力？`, '批量删除', { type: 'warning' })
  } catch {
    return
  }
  try {
    await batchDeleteAbilities(selectedIds.value)
    ElMessage.success('已删除')
    selectedIds.value = []
    await load()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function batchConfirm() {
  if (!selectedIds.value.length) return
  try {
    await batchConfirmAbilities(selectedIds.value, true)
    ElMessage.success(`已确认 ${selectedIds.value.length} 条能力`)
    selectedIds.value = []
    await load()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function confirm(a) {
  try {
    await updateAbility(a.id, { confirmed: !a.confirmed })
    await load()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

function edit(a) {
  editForm.value = {
    id: a.id,
    kind: a.kind,
    name: a.name,
    description: a.description,
    source: a.source || '',
  }
  editVisible.value = true
}

function addAbility() {
  editForm.value = {
    id: null,
    kind: filter.value === 'all' ? 'project' : filter.value,
    name: '',
    description: '',
    source: '',
  }
  editVisible.value = true
}

async function saveEdit() {
  const f = editForm.value
  if (!f.name.trim()) {
    ElMessage.warning('请填写名称')
    return
  }
  try {
    const payload = { kind: f.kind, name: f.name, description: f.description, source: f.source }
    if (f.id) await updateAbility(f.id, payload)
    else await createAbility(payload)
    ElMessage.success('已保存')
    editVisible.value = false
    await load()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function remove(a) {
  try {
    await ElMessageBox.confirm(`删除能力「${a.name}」？`, '确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await deleteAbility(a.id)
    ElMessage.success('已删除')
    await load()
  } catch (e) {
    ElMessage.error(e.message)
  }
}

function openGenerate() {
  resumeText.value = ''
  generateVisible.value = true
}

async function doGenerate() {
  if (!targetPosition.value.trim()) {
    ElMessage.warning('请先填写目标岗位')
    return
  }
  generating.value = true
  try {
    const res = await generateResumeSkills(selectedIds.value, targetPosition.value.trim())
    resumeText.value = res.content
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    generating.value = false
  }
}

async function regenerate() {
  resumeText.value = ''
  await doGenerate()
}

async function copyResume() {
  try {
    await navigator.clipboard.writeText(resumeText.value)
    ElMessage.success('已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请手动选中文本复制')
  }
}

async function openFullResume() {
  fullResumeData.value = null
  fullResumeVisible.value = true
  try {
    const p = await getResumeProfile()
    if (p) {
      fullResume.value = {
        name: p.name || '', phone: p.phone || '', email: p.email || '',
        native: p.native || '', birth: p.birth || '', targetPosition: p.target_position || '',
        eduTime: p.edu_time || '', eduSchool: p.edu_school || '', eduMajor: p.edu_major || '',
        eduGpa: p.edu_gpa || '', eduCourses: p.edu_courses || '', photo: p.photo || '',
      }
    }
  } catch {
    // 静默失败，不打断用户
  }
}

function pickPhoto() {
  photoInput.value.click()
}

function onPhotoChange(e) {
  const file = e.target.files && e.target.files[0]
  e.target.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    ElMessage.warning('请选择图片文件')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    fullResume.value.photo = reader.result
  }
  reader.readAsDataURL(file)
}

function removePhoto() {
  fullResume.value.photo = ''
}

async function doGenerateFull() {
  if (!fullResume.value.targetPosition.trim()) {
    ElMessage.warning('请先填写求职意向')
    return
  }
  generatingFull.value = true
  fullResumeData.value = null
  try {
    const res = await generateFullResume({
      ability_ids: selectedIds.value,
      target_position: fullResume.value.targetPosition.trim(),
    })
    fullResumeData.value = res
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    generatingFull.value = false
  }
}

function splitLines(v) {
  return (v || '').split('\n').map((x) => x.trim()).filter(Boolean)
}

function addProject() {
  fullResumeData.value.projects.push({ time: '', name: '', role: '', bullets: [] })
}

function exportPdf() {
  const frame = resumeFrameRef.value
  if (frame && frame.contentWindow) {
    frame.contentWindow.focus()
    frame.contentWindow.print()
  }
}

async function saveProfile() {
  try {
    const d = fullResume.value
    await saveResumeProfile({
      name: d.name, phone: d.phone, email: d.email, native: d.native, birth: d.birth,
      target_position: d.targetPosition,
      edu_time: d.eduTime, edu_school: d.eduSchool, edu_major: d.eduMajor,
      edu_gpa: d.eduGpa, edu_courses: d.eduCourses, photo: d.photo,
    })
    ElMessage.success('个人信息已保存，下次打开自动填充')
  } catch (e) {
    ElMessage.error(e.message)
  }
}

onMounted(load)
</script>

<style scoped>
.abilities-view {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 16px 20px;
}
.abilities-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.toolbar-left {
  display: flex;
  align-items: center;
  gap: 14px;
}
.title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ability-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.ability-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 12px 16px;
  transition: background 0.2s, border-color 0.2s;
}
.ability-card.is-pending {
  background: #fdf6ec;
  border-color: #faecd8;
}
.ability-card.is-confirmed {
  background: #f0f9eb;
  border-color: #e1f3d8;
}
.ability-check {
  flex-shrink: 0;
  margin-top: 2px;
}
.kind-tag {
  flex-shrink: 0;
  margin-top: 2px;
}
.ability-main {
  flex: 1;
  min-width: 0;
}
.ability-name {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.ability-desc {
  font-size: 13px;
  color: #606266;
  margin-top: 4px;
  line-height: 1.6;
}
.ability-source {
  font-size: 12px;
  color: #909399;
  margin-top: 6px;
}
.ability-actions {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}
.generate-loading {
  padding: 16px;
  color: #409eff;
  text-align: center;
}
.resume-box {
  max-height: 360px;
  overflow-y: auto;
  background: #f7f8fa;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 12px 14px;
  margin-bottom: 10px;
}
.resume-text {
  margin: 0;
  word-break: break-word;
  font-size: 13px;
  line-height: 1.7;
  color: #303133;
}
.resume-text :deep(p) {
  margin: 0 0 6px;
}
.resume-text :deep(strong) {
  color: #303133;
}
.resume-actions {
  display: flex;
  gap: 10px;
}
.photo-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.photo-preview {
  width: 64px;
  height: 80px;
  object-fit: cover;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
}
.photo-empty {
  width: 64px;
  height: 80px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px dashed #dcdfe6;
  border-radius: 4px;
  color: #c0c4cc;
  font-size: 12px;
}
.edit-collapse {
  margin-bottom: 10px;
}
.edit-block {
  margin-bottom: 14px;
}
.edit-label {
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 6px;
}
.edit-line {
  display: flex;
  gap: 6px;
  align-items: center;
  margin-bottom: 6px;
}
.edit-line3 {
  display: grid;
  grid-template-columns: 1fr 1.2fr 1fr;
  gap: 6px;
  margin-bottom: 6px;
}
.edit-project {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 8px;
  margin-bottom: 10px;
}
.resume-preview {
  margin-top: 12px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  height: 520px;
  overflow: hidden;
  background: #f5f7fa;
}
.resume-frame {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
}
</style>

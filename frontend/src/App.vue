<template>
  <div class="app">
    <header class="app-header">
      <div class="brand">
        <span class="logo">职迹</span>
      </div>
      <div class="header-search">
        <el-autocomplete
          v-model="searchKeyword"
          placeholder="搜索笔记 / 文档内容…"
          :fetch-suggestions="querySearch"
          :trigger-on-focus="false"
          clearable
          size="small"
          @select="onSearchSelect"
        >
          <template #default="{ item }">
            <div class="search-item">
              <div class="search-item-title">{{ item.title }}</div>
              <div class="search-item-sub">{{ item.folder_name }}<span v-if="item.snippet"> · {{ item.snippet }}</span></div>
            </div>
          </template>
        </el-autocomplete>
      </div>
      <div class="nav">
        <el-button :type="view === 'dashboard' ? 'primary' : 'default'" size="small" @click="view = 'dashboard'">成长看板</el-button>
        <el-button :type="view === 'materials' ? 'primary' : 'default'" size="small" @click="view = 'materials'">材料管理</el-button>
        <el-button :type="view === 'abilities' ? 'primary' : 'default'" size="small" @click="view = 'abilities'">能力证据</el-button>
        <el-button :type="view === 'gap' ? 'primary' : 'default'" size="small" @click="view = 'gap'">岗位分析</el-button>
        <el-button :type="view === 'plan' ? 'primary' : 'default'" size="small" @click="view = 'plan'">学习计划</el-button>
        <el-button :type="view === 'interview' ? 'primary' : 'default'" size="small" @click="view = 'interview'">面试自测</el-button>
        <el-button :type="view === 'ask' ? 'primary' : 'default'" size="small" @click="view = 'ask'">笔记问答</el-button>
        <el-button :type="view === 'settings' ? 'primary' : 'default'" size="small" @click="view = 'settings'">设置</el-button>
        <el-button size="small" text @click="helpVisible = true">帮助</el-button>
      </div>
    </header>

    <DashboardView v-if="view === 'dashboard'" @navigate="view = $event" />
    <AbilitiesView v-else-if="view === 'abilities'" />
    <GapAnalysisView v-else-if="view === 'gap'" />
    <StudyPlanView v-else-if="view === 'plan'" />
    <InterviewView v-else-if="view === 'interview'" />
    <AskView v-else-if="view === 'ask'" />
    <SettingsView v-else-if="view === 'settings'" />

    <div v-else class="layout">
      <aside class="sidebar">
        <el-tabs v-model="kind" class="kind-tabs">
          <el-tab-pane label="笔记" name="note" />
          <el-tab-pane label="成果" name="achievement" />
        </el-tabs>

        <div class="sidebar-tools">
          <template v-if="kind === 'achievement'">
            <el-button type="primary" @click="pickImage">＋ 上传图片</el-button>
            <input ref="imageInput" type="file" accept="image/*" multiple style="display: none" @change="onImagesPicked" />
          </template>
          <template v-else>
            <el-button type="primary" @click="pickFolder">＋ 上传文件夹</el-button>
            <el-button @click="newFolder">＋ 新建文件夹</el-button>
            <input ref="folderInput" type="file" webkitdirectory style="display: none" @change="onFolderPicked" />
          </template>
        </div>

        <div v-if="kind !== 'achievement'" class="tree-wrap">
          <el-tree
            :key="treeVersion"
            :data="tree"
            :props="{ label: 'name', children: 'children' }"
            node-key="id"
            highlight-current
            default-expand-all
            :expand-on-click-node="false"
            @node-click="onFolderClick"
          >
            <template #default="{ node, data }">
              <span class="tree-node" @contextmenu.prevent="onFolderContextMenu($event, data)">
                <span class="tree-node-label">{{ node.label }}</span>
              </span>
            </template>
          </el-tree>
          <el-empty v-if="!tree.length" description="还没有文件夹，先上传或新建" :image-size="60" />
        </div>
      </aside>

      <main class="content" ref="contentRef">
        <template v-if="kind === 'achievement'">
          <div class="achievement-view">
            <div class="achievement-toolbar">
              <span class="cur-folder">成果</span>
              <div class="doc-list-actions">
                <el-button size="small" type="primary" :disabled="!selectedDocIds.length" :loading="extracting" @click="extractSelected">
                  AI 抽取能力{{ selectedDocIds.length ? `（已选 ${selectedDocIds.length}）` : '' }}
                </el-button>
              </div>
            </div>
            <div class="achievement-grid">
              <div v-for="d in documents" :key="d.id" class="achievement-card">
                <div class="achievement-img-wrap">
                  <el-image :src="d.content" class="achievement-img" :preview-src-list="[d.content]" fit="cover" preview-teleported />
                  <el-checkbox
                    class="achievement-check"
                    :model-value="selectedDocIds.includes(d.id)"
                    @change="toggleSelect(d.id)"
                  />
                </div>
                <el-input v-model="d.description" size="small" class="achievement-desc-input" placeholder="描述这个奖项，如：蓝桥杯全国二等奖" @change="saveDesc(d)" />
                <el-button size="small" type="danger" class="achievement-del" @click="removeDoc(d)">删除</el-button>
              </div>
              <el-empty v-if="!documents.length" description="还没有成果，点左侧「上传图片」添加" />
            </div>
          </div>
        </template>
        <template v-else>
        <section class="doc-list" :style="{ height: docListHeight + 'px' }">
          <div class="doc-list-header">
            <span class="cur-folder">{{ currentFolder ? currentFolder.name : '请选择左侧文件夹' }}</span>
            <div class="doc-list-actions">
              <el-button size="small" type="primary" :disabled="!selectedDocIds.length" :loading="extracting" @click="extractSelected">
                AI 抽取能力{{ selectedDocIds.length ? `（已选 ${selectedDocIds.length}）` : '' }}
              </el-button>
              <el-button size="small" @click="newDoc">＋ 新建文档</el-button>
            </div>
          </div>
          <div class="doc-list-selectbar">
            <el-checkbox
              :model-value="allSelected"
              :indeterminate="someSelected && !allSelected"
              @change="toggleAll"
            >
              全选当前文件夹
            </el-checkbox>
            <span class="selected-count">已选 {{ selectedDocIds.length }} 篇</span>
          </div>
          <div
            v-for="d in documents"
            :key="d.id"
            class="doc-item"
            :class="{ active: currentDoc && currentDoc.id === d.id }"
            @contextmenu.prevent="onDocContextMenu($event, d)"
          >
            <el-checkbox
              :model-value="selectedDocIds.includes(d.id)"
              @change="toggleSelect(d.id)"
              @click.stop
            />
            <span class="doc-name" @click="openDoc(d)">
              {{ d.title }}
              <span v-if="d.folder_id && d.folder_id !== currentFolder.id" class="doc-subfolder">（{{ d.folder_name }}）</span>
            </span>
          </div>
          <el-empty
            v-if="!documents.length"
            :description="currentFolder ? '该文件夹下暂无文档' : '请在左侧选择文件夹'"
            :image-size="50"
          />
        </section>

        <div class="resizer" @mousedown="startResize"></div>

        <section class="doc-viewer">
          <template v-if="currentDoc">
            <div class="doc-viewer-toolbar">
              <el-input v-model="docTitle" style="width: 320px" />
              <el-button-group v-if="currentDoc.doc_type !== 'image'">
                <el-button :type="mode === 'preview' ? 'primary' : 'default'" @click="mode = 'preview'">预览</el-button>
                <el-button :type="mode === 'edit' ? 'primary' : 'default'" @click="mode = 'edit'">编辑</el-button>
              </el-button-group>
              <el-button type="primary" :loading="saving" @click="saveDoc">保存</el-button>
            </div>
            <div class="doc-viewer-body">
              <template v-if="currentDoc.doc_type === 'image'">
                <div class="image-viewer">
                  <img :src="currentDoc.content" class="image-content" alt="图片" />
                  <div class="image-desc">
                    <span class="image-desc-label">奖项描述：</span>
                    <el-input v-model="docDescription" placeholder="描述这个奖项，例如：蓝桥杯全国二等奖" />
                  </div>
                </div>
              </template>
              <template v-else>
                <el-input
                  v-show="mode === 'edit'"
                  v-model="docContent"
                  type="textarea"
                  class="md-input"
                  resize="none"
                />
                <div v-show="mode === 'preview'" class="md-preview" v-html="rendered"></div>
              </template>
            </div>
          </template>
          <div v-else class="welcome-panel">
            <template v-if="currentFolder">
              <div class="welcome-folder">{{ currentFolder.name }}</div>
              <div class="stat-cards">
                <div class="stat-card">
                  <div class="stat-num">{{ documents.length }}</div>
                  <div class="stat-label">文档</div>
                </div>
                <div class="stat-card">
                  <div class="stat-num">{{ subFolderCount }}</div>
                  <div class="stat-label">子文件夹</div>
                </div>
              </div>
            </template>
            <div v-else class="welcome-title">欢迎使用职迹</div>
            <div class="welcome-steps">
              <el-steps :active="currentFolder ? 1 : 0" align-center finish-status="success">
                <el-step title="导入材料" description="上传笔记 / 项目文件夹" />
                <el-step title="提炼证据" description="AI 抽取能力证据" />
                <el-step title="岗位分析" description="对标岗位找差距" />
              </el-steps>
            </div>
          </div>
        </section>
        </template>
      </main>
    </div>
  </div>

  <el-dialog v-model="helpVisible" title="使用指引" width="620px">
    <div class="help-body">
      <div class="help-item">
        <div class="help-step">1</div>
        <div>
          <div class="help-title">导入材料</div>
          <div class="help-desc">在「材料管理」上传笔记文件夹；证书等奖项在「成果」分区上传图片并填写描述。</div>
        </div>
      </div>
      <div class="help-item">
        <div class="help-step">2</div>
        <div>
          <div class="help-title">确认能力证据</div>
          <div class="help-desc">
            勾选文档后点「AI 抽取能力」，到「能力证据」页核对、修改并确认。项目经历可直接「手动添加」，
            不必调用 AI。
          </div>
        </div>
      </div>
      <div class="help-item">
        <div class="help-step">3</div>
        <div>
          <div class="help-title">对标岗位并规划</div>
          <div class="help-desc">
            在「岗位分析」粘贴 JD 查看差距（已匹配 / 证据较弱 / 暂缺），再生成学习计划；
            勾选能力后可在「能力证据」页生成简历并导出 PDF。
          </div>
        </div>
      </div>
      <div class="help-note">
        隐私说明：只有在你手动触发 AI 功能时，系统才会把相关文本发送给大模型服务。
        可在「设置」关闭 AI 授权，关闭后系统不再发送任何资料。AI 生成的内容均为草稿，请核对后使用。
      </div>
    </div>
    <template #footer>
      <el-button type="primary" @click="closeHelp">开始使用</el-button>
    </template>
  </el-dialog>

  <teleport to="body">
    <div ref="menuRef" v-if="menu.visible" class="ctx-menu" :style="{ left: menu.x + 'px', top: menu.y + 'px' }">
      <div
        v-for="(item, i) in menu.items"
        :key="i"
        class="ctx-item"
        :class="{ danger: item.danger }"
        @click="runMenuAction(item)"
      >
        {{ item.label }}
      </div>
    </div>
  </teleport>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import AbilitiesView from './AbilitiesView.vue'
import AskView from './AskView.vue'
import DashboardView from './DashboardView.vue'
import GapAnalysisView from './GapAnalysisView.vue'
import InterviewView from './InterviewView.vue'
import SettingsView from './SettingsView.vue'
import StudyPlanView from './StudyPlanView.vue'
import {
  createDocument,
  createFolder,
  deleteDocument,
  deleteFolder,
  extractAbilities,
  extractFolderAbilities,
  getDocument,
  listDocuments,
  listDocumentsRecursive,
  listFolders,
  renameFolder as renameFolderApi,
  searchDocuments,
  updateDocument,
  uploadFolder,
} from './api'

const kind = ref('note')
const folders = ref([])
const treeVersion = ref(0)
const currentFolder = ref(null)
const documents = ref([])
const currentDoc = ref(null)
const docTitle = ref('')
const docContent = ref('')
const docDescription = ref('')
const mode = ref('preview')
const saving = ref(false)
const folderInput = ref(null)
const imageInput = ref(null)
const contentRef = ref(null)
const docListHeight = ref(280)
const menu = ref({ visible: false, x: 0, y: 0, items: [], target: null })
const menuRef = ref(null)
const view = ref('dashboard')
const VIEW_NAMES = ['dashboard', 'materials', 'abilities', 'gap', 'plan', 'interview', 'ask', 'settings']

function syncViewFromHash() {
  const h = location.hash.replace(/^#\/?/, '')
  if (VIEW_NAMES.includes(h)) {
    view.value = h
  }
}

watch(view, (v) => {
  history.replaceState(null, '', '#/' + v)
})
const selectedDocIds = ref([])
const extracting = ref(false)
const searchKeyword = ref('')
const helpVisible = ref(false)

function closeHelp() {
  localStorage.setItem('zhiji_onboarded', '1')
  helpVisible.value = false
}

const tree = computed(() => buildTree(folders.value))
const rendered = computed(() => marked.parse(docContent.value || ''))
const subFolderCount = computed(() =>
  currentFolder.value
    ? folders.value.filter((f) => f.parent_id === currentFolder.value.id).length
    : 0,
)

function buildTree(list) {
  const map = {}
  const roots = []
  list.forEach((f) => {
    map[f.id] = { ...f, children: [] }
  })
  list.forEach((f) => {
    const node = map[f.id]
    if (f.parent_id && map[f.parent_id]) map[f.parent_id].children.push(node)
    else roots.push(node)
  })
  return roots
}

async function loadFolders() {
  try {
    folders.value = await listFolders(kind.value)
    treeVersion.value++
  } catch (e) {
    ElMessage.error(e.message)
  }
}

async function loadDocuments(folderId) {
  documents.value = await listDocumentsRecursive(folderId)
}

function onFolderClick(data) {
  currentFolder.value = data
  currentDoc.value = null
  loadDocuments(data.id)
}

async function openDoc(d) {
  const full = await getDocument(d.id)
  currentDoc.value = full
  docTitle.value = full.title
  docContent.value = full.content
  docDescription.value = full.description || ''
  mode.value = 'preview'
}

async function querySearch(q, cb) {
  if (!q.trim()) {
    cb([])
    return
  }
  try {
    const results = await searchDocuments(q)
    cb(
      results.map((r) => ({
        value: r.title,
        title: r.title,
        folder_name: r.folder_name,
        snippet: r.snippet,
        folderId: r.folder_id,
        kind: r.kind,
        docId: r.id,
      })),
    )
  } catch {
    cb([])
  }
}

async function onSearchSelect(item) {
  searchKeyword.value = ''
  view.value = 'materials'
  kind.value = item.kind
  await nextTick()
  await loadFolders()
  const folder = folders.value.find((f) => f.id === item.folderId)
  if (!folder) return
  currentFolder.value = folder
  currentDoc.value = null
  await loadDocuments(folder.id)
  await openDoc({ id: item.docId })
}

const allSelected = computed(() => {
  const ids = documents.value.map((d) => d.id)
  return ids.length > 0 && ids.every((id) => selectedDocIds.value.includes(id))
})

const someSelected = computed(() =>
  documents.value.some((d) => selectedDocIds.value.includes(d.id)),
)

function toggleAll(val) {
  const ids = documents.value.map((d) => d.id)
  if (val) {
    const set = new Set(selectedDocIds.value)
    ids.forEach((id) => set.add(id))
    selectedDocIds.value = Array.from(set)
  } else {
    selectedDocIds.value = selectedDocIds.value.filter((id) => !ids.includes(id))
  }
}

function toggleSelect(id) {
  const i = selectedDocIds.value.indexOf(id)
  if (i >= 0) selectedDocIds.value.splice(i, 1)
  else selectedDocIds.value.push(id)
}

async function extractSelected() {
  if (!selectedDocIds.value.length) return
  extracting.value = true
  try {
    const result = await extractAbilities(selectedDocIds.value)
    ElMessage.success(`抽取成功，新增 ${result.length} 条能力证据`)
    selectedDocIds.value = []
    view.value = 'abilities'
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    extracting.value = false
  }
}

async function extractFolder(folder) {
  try {
    await ElMessageBox.confirm(
      `将全选「${folder.name}」及其所有子文件夹中的全部文档，并抽取能力证据。是否继续？`,
      '全选并抽取能力',
      { type: 'warning', confirmButtonText: '开始抽取', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  extracting.value = true
  try {
    const result = await extractFolderAbilities(folder.id)
    ElMessage.success(`抽取成功，新增 ${result.length} 条能力证据`)
    view.value = 'abilities'
  } catch (e) {
    ElMessage.error(e.message)
  } finally {
    extracting.value = false
  }
}

function pickFolder() {
  folderInput.value.click()
}

function pickImage() {
  imageInput.value.click()
}

async function onImagesPicked(e) {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  const imgs = files.filter((f) => /\.(jpg|jpeg|png|gif|bmp|webp)$/i.test(f.name))
  if (!imgs.length) {
    ElMessage.warning('请选择图片文件')
    return
  }
  const items = []
  for (const f of imgs) {
    const content = await readAsDataURL(f)
    items.push({ path: '成果/' + f.name, content })
  }
  try {
    const r = await uploadFolder('achievement', items)
    ElMessage.success(`上传成功：新增 ${r.documents_created} 张图片`)
    await loadFolders()
    const root = folders.value.find((f) => f.name === '成果' && !f.parent_id)
    if (root) {
      currentFolder.value = root
      await loadDocuments(root.id)
    }
  } catch (err) {
    ElMessage.error(err.message)
  }
}

async function saveDesc(d) {
  try {
    await updateDocument(d.id, { description: d.description || '' })
    ElMessage.success('描述已保存')
  } catch (err) {
    ElMessage.error(err.message)
  }
}

function readAsDataURL(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

async function onFolderPicked(e) {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  const isImage = (name) => /\.(jpg|jpeg|png|gif|bmp|webp)$/i.test(name)
  const isCode = (name) => /\.(cpp|cc|cxx|c|h|hpp|py|java|js|ts|go|rs|cs|php|html|css|sql|sh)$/i.test(name)
  const isText = (name) => /\.(md|txt|markdown)$/i.test(name)

  let allowed
  if (kind.value === 'achievement') {
    allowed = files.filter((f) => isImage(f.name))
    if (!allowed.length) {
      ElMessage.warning('成果区请上传图片（jpg/png 等）')
      return
    }
  } else if (kind.value === 'project') {
    allowed = files.filter((f) => isText(f.name) || isCode(f.name))
    if (!allowed.length) {
      ElMessage.warning('项目经历区请上传代码或文档文件')
      return
    }
  } else {
    allowed = files.filter((f) => isText(f.name))
    if (!allowed.length) {
      ElMessage.warning('笔记区请上传 .md 或 .txt 文件')
      return
    }
  }

  const tooBig = allowed.find((f) => f.size > 20 * 1024 * 1024)
  if (tooBig) {
    ElMessage.error(`文件过大：${tooBig.name}（单个文件上限 20 MB）`)
    return
  }
  const items = []
  for (const f of allowed) {
    const content = isImage(f.name) ? await readAsDataURL(f) : await f.text()
    items.push({ path: f.webkitRelativePath || f.name, content })
  }
  try {
    const r = await uploadFolder(kind.value, items)
    ElMessage.success(`上传成功：新增 ${r.folders_created} 个文件夹、${r.documents_created} 篇文档`)
    await loadFolders()
    const top = items[0].path.split('/')[0]
    const found = folders.value.find((f) => f.name === top && !f.parent_id)
    if (found) onFolderClick(found)
  } catch (err) {
    ElMessage.error(err.message)
  }
}

function newFolder() {
  promptNewFolder(currentFolder.value)
}

function newDoc() {
  if (!currentFolder.value) {
    ElMessage.warning('请先在左侧选择一个文件夹')
    return
  }
  promptNewDoc(currentFolder.value)
}

function promptNewFolder(parent) {
  ElMessageBox.prompt('输入文件夹名称', '新建文件夹', { inputValue: '' })
    .then(async ({ value }) => {
      await createFolder({ name: value, parent_id: parent ? parent.id : null, kind: kind.value })
      ElMessage.success('已创建')
      await loadFolders()
    })
    .catch(() => {})
}

function promptNewDoc(parent) {
  ElMessageBox.prompt('输入文档名称（如 xxx.md）', '新建文档', { inputValue: '' })
    .then(async ({ value }) => {
      const doc = await createDocument({ folder_id: parent.id, title: value, content: '', tags: [] })
      ElMessage.success('已创建')
      await loadDocuments(parent.id)
      await openDoc(doc)
    })
    .catch(() => {})
}

async function saveDoc() {
  if (!currentDoc.value) return
  saving.value = true
  try {
    await updateDocument(currentDoc.value.id, {
      title: docTitle.value,
      content: docContent.value,
      description: docDescription.value,
    })
    ElMessage.success('已保存')
    await loadDocuments(currentFolder.value.id)
  } catch (err) {
    ElMessage.error(err.message)
  } finally {
    saving.value = false
  }
}

async function removeDoc(d) {
  try {
    await ElMessageBox.confirm(`删除文档「${d.title}」？`, '确认', { type: 'warning' })
  } catch {
    return
  }
  await deleteDocument(d.id)
  ElMessage.success('已删除')
  if (currentDoc.value && currentDoc.value.id === d.id) currentDoc.value = null
  await loadDocuments(currentFolder.value.id)
}

async function removeFolder(data) {
  try {
    await ElMessageBox.confirm(`删除文件夹「${data.name}」及其下所有子文件夹和文档？`, '确认删除', { type: 'warning' })
  } catch {
    return
  }
  await deleteFolder(data.id)
  ElMessage.success('已删除')
  if (currentFolder.value && currentFolder.value.id === data.id) {
    currentFolder.value = null
    currentDoc.value = null
    documents.value = []
  }
  await loadFolders()
}

function renameFolder(folder) {
  ElMessageBox.prompt('输入新的文件夹名称', '重命名', { inputValue: folder.name })
    .then(async ({ value }) => {
      await renameFolderApi(folder.id, value)
      if (currentFolder.value && currentFolder.value.id === folder.id) {
        currentFolder.value.name = value
      }
      ElMessage.success('已重命名')
      await loadFolders()
    })
    .catch(() => {})
}

function renameDoc(doc) {
  ElMessageBox.prompt('输入新的文档名称', '重命名', { inputValue: doc.title })
    .then(async ({ value }) => {
      await updateDocument(doc.id, { title: value })
      ElMessage.success('已重命名')
      await loadDocuments(currentFolder.value.id)
    })
    .catch(() => {})
}

async function showMenu(e, items, target) {
  menu.value = { visible: true, x: e.clientX, y: e.clientY, items, target }
  await nextTick()
  const el = menuRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  let x = e.clientX
  let y = e.clientY
  // 超出屏幕右边界或底部时，翻转方向，保证菜单完整可见
  if (x + rect.width > window.innerWidth) x = Math.max(0, window.innerWidth - rect.width - 8)
  if (y + rect.height > window.innerHeight) y = Math.max(0, y - rect.height)
  menu.value.x = x
  menu.value.y = y
}

function onFolderContextMenu(e, data) {
  showMenu(
    e,
    [
      { label: '重命名', action: 'renameFolder' },
      { label: '新建子文件夹', action: 'newSubFolder' },
      { label: '新建文档', action: 'newDocInFolder' },
      { label: '全选并抽取能力', action: 'extractFolder' },
      { label: '删除文件夹', action: 'deleteFolder', danger: true },
    ],
    data,
  )
}

function onDocContextMenu(e, d) {
  showMenu(
    e,
    [
      { label: '重命名', action: 'renameDoc' },
      { label: '删除文档', action: 'deleteDoc', danger: true },
    ],
    d,
  )
}

function closeMenu() {
  menu.value.visible = false
}

function runMenuAction(item) {
  const t = menu.value.target
  closeMenu()
  if (item.action === 'newSubFolder') promptNewFolder(t)
  else if (item.action === 'newDocInFolder') promptNewDoc(t)
  else if (item.action === 'extractFolder') extractFolder(t)
  else if (item.action === 'deleteFolder') removeFolder(t)
  else if (item.action === 'deleteDoc') removeDoc(t)
  else if (item.action === 'renameFolder') renameFolder(t)
  else if (item.action === 'renameDoc') renameDoc(t)
}

function startResize(e) {
  const startY = e.clientY
  const startH = docListHeight.value
  const contentH = contentRef.value ? contentRef.value.clientHeight : 600
  const maxH = Math.max(contentH - 140, 120)
  const onMove = (ev) => {
    const newH = startH + (ev.clientY - startY)
    docListHeight.value = Math.min(Math.max(newH, 100), maxH)
  }
  const onUp = () => {
    document.removeEventListener('mousemove', onMove)
    document.removeEventListener('mouseup', onUp)
  }
  document.addEventListener('mousemove', onMove)
  document.addEventListener('mouseup', onUp)
}

watch(kind, async () => {
  currentFolder.value = null
  currentDoc.value = null
  documents.value = []
  await loadFolders()
  if (kind.value === 'achievement') {
    const root = folders.value.find((f) => f.name === '成果' && !f.parent_id)
    if (root) {
      currentFolder.value = root
      await loadDocuments(root.id)
    }
  }
})

onMounted(() => {
  syncViewFromHash()
  loadFolders()
  document.addEventListener('click', closeMenu)
  if (!localStorage.getItem('zhiji_onboarded')) helpVisible.value = true
})
</script>

<style>
html,
body,
#app {
  height: 100%;
  margin: 0;
}
body {
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif;
  background: #f5f7fa;
}
.ctx-menu {
  position: fixed;
  z-index: 3000;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.12);
  padding: 4px 0;
  min-width: 140px;
}
.ctx-item {
  padding: 8px 16px;
  font-size: 13px;
  color: #303133;
  cursor: pointer;
}
.ctx-item:hover {
  background: #f5f7fa;
}
.ctx-item.danger {
  color: #f56c6c;
}
.search-item {
  padding: 2px 0;
  line-height: 1.5;
}
.search-item-title {
  font-size: 13px;
  color: #303133;
}
.search-item-sub {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.help-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.help-item {
  display: flex;
  gap: 12px;
}
.help-step {
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #409eff;
  color: #fff;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.help-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.help-desc {
  font-size: 13px;
  color: #606266;
  line-height: 1.7;
  margin-top: 4px;
}
.help-note {
  font-size: 12.5px;
  color: #909399;
  line-height: 1.7;
  background: #f7f8fa;
  border-radius: 6px;
  padding: 10px 12px;
}
</style>

<style scoped>
.app {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.app-header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 20px;
  height: 56px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
}
.brand {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-shrink: 0;
}
.logo {
  font-size: 22px;
  font-weight: 700;
  color: #409eff;
}
.header-search {
  flex: 1;
  max-width: 480px;
  margin: 0 auto;
}
.header-search :deep(.el-autocomplete) {
  width: 100%;
}
.nav {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.layout {
  flex: 1;
  display: flex;
  min-height: 0;
}

.sidebar {
  width: 280px;
  background: #fff;
  border-right: 1px solid #e4e7ed;
  display: flex;
  flex-direction: column;
}
.kind-tabs {
  padding: 0 12px;
}
.sidebar-tools {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-bottom: 1px solid #ebeef5;
}
.sidebar-tools :deep(.el-button) {
  width: 100%;
  margin-left: 0;
}
.tree-wrap {
  flex: 1;
  overflow-y: auto;
  padding: 8px 6px;
}
.tree-node {
  display: flex;
  align-items: center;
  width: 100%;
  padding-right: 4px;
}
.tree-node-label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 16px;
}
.achievement-view {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
}
.achievement-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
}
.achievement-grid {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 16px;
  align-content: start;
}
.achievement-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  padding: 10px;
  background: #fff;
}
.achievement-img-wrap {
  position: relative;
  width: 100%;
  height: 180px;
}
.achievement-img {
  width: 100%;
  height: 100%;
}
.achievement-img :deep(.el-image__inner) {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: 4px;
}
.achievement-check {
  position: absolute;
  top: 6px;
  left: 6px;
}
.achievement-del {
  align-self: flex-start;
}

.doc-list {
  flex-shrink: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow-y: auto;
  padding: 12px;
}
.doc-list-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.cur-folder {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.doc-list-actions {
  display: flex;
  gap: 8px;
}
.doc-list-selectbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.selected-count {
  font-size: 12px;
  color: #909399;
}
.doc-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-radius: 4px;
  cursor: pointer;
}
.doc-item:hover {
  background: #f5f7fa;
}
.doc-item.active {
  background: #ecf5ff;
}
.doc-name {
  flex: 1;
  font-size: 14px;
  color: #303133;
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.doc-subfolder {
  font-size: 12px;
  color: #909399;
}

.resizer {
  height: 12px;
  flex-shrink: 0;
  cursor: row-resize;
  display: flex;
  align-items: center;
  justify-content: center;
}
.resizer::before {
  content: '';
  width: 48px;
  height: 3px;
  border-radius: 2px;
  background: #dcdfe6;
}
.resizer:hover::before {
  background: #409eff;
}

.doc-viewer {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
}
.doc-viewer-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-bottom: 1px solid #ebeef5;
}
.doc-viewer-body {
  flex: 1;
  min-height: 0;
}
.md-input {
  height: 100%;
}
.md-input :deep(.el-textarea__inner) {
  height: 100%;
  min-height: 100%;
  border: none;
  box-shadow: none;
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  font-size: 14px;
  line-height: 1.7;
}
.md-preview {
  height: 100%;
  overflow-y: auto;
  padding: 20px 28px;
  line-height: 1.7;
  color: #303133;
}
.image-viewer {
  height: 100%;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}
.image-content {
  max-width: 100%;
  max-height: 70%;
  object-fit: contain;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  background: #f7f8fa;
}
.image-desc {
  width: 100%;
  max-width: 480px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.image-desc-label {
  flex-shrink: 0;
  font-size: 13px;
  color: #606266;
}

.welcome-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 24px;
  padding: 24px;
}
.welcome-folder,
.welcome-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}
.stat-cards {
  display: flex;
  gap: 16px;
}
.stat-card {
  min-width: 120px;
  padding: 16px 20px;
  background: #f7f8fa;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  text-align: center;
}
.stat-num {
  font-size: 26px;
  font-weight: 700;
  color: #409eff;
}
.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}
.welcome-steps {
  width: 100%;
  max-width: 560px;
}
</style>

// 简历 HTML 模板（保留原模板版式：左侧蓝带、胶囊标题、右上证件照、A4 打印导出）
// 内容按「技术岗」改造：个人信息 / 教育背景 / 专业技能 / 项目经历 / 荣誉与成果 / 自我评价

const RESUME_CSS = `
:root { --primary-blue:#1c4d78; --light-blue:#d6e4f2; --accent-blue:#c5daf0; --text-main:#2c2c2c; --text-sub:#596979; --bg-page:#f0f2f5; }
* { box-sizing:border-box; margin:0; padding:0; }
body { font-family:"PingFang SC","Microsoft YaHei","Hiragino Sans GB","Helvetica Neue",Arial,sans-serif; background-color:var(--bg-page); color:var(--text-main); display:flex; flex-direction:column; align-items:center; padding:24px 0 40px; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
.toolbar { width:210mm; margin-bottom:14px; display:flex; justify-content:flex-end; gap:10px; }
.toolbar button { background-color:var(--primary-blue); color:#fff; border:none; padding:8px 16px; border-radius:6px; font-size:13px; cursor:pointer; transition:opacity .2s; }
.toolbar button:hover { opacity:.9; }
.resume-page { width:210mm; min-height:297mm; background:#fff; position:relative; padding:16mm 16mm 14mm 20mm; box-shadow:0 6px 24px rgba(0,0,0,.12); }
.left-ribbon { position:absolute; top:0; left:0; width:10.5mm; height:86mm; background-color:var(--primary-blue); border-bottom-right-radius:10.5mm; display:flex; align-items:center; justify-content:center; z-index:2; }
.left-ribbon-shadow { position:absolute; top:0; left:0; width:10.5mm; height:92mm; background-color:var(--accent-blue); border-bottom-right-radius:10.5mm; z-index:1; }
.left-ribbon span { color:#fff; font-size:13px; letter-spacing:2.5px; writing-mode:vertical-rl; text-orientation:mixed; font-weight:500; margin-top:-6mm; }
.header { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:6mm; }
.header h1 { font-size:26px; font-weight:700; color:var(--primary-blue); letter-spacing:2px; }
.header .job-intent { font-size:15px; font-weight:600; color:var(--primary-blue); }
.section { margin-bottom:4mm; }
.info-wrapper { display:flex; justify-content:space-between; align-items:flex-start; gap:6mm; margin-bottom:5.5mm; }
.info-left { flex:1; }
.photo-box { width:30mm; height:39mm; background-color:#f3f5f8; border:1px solid #e1e6ec; overflow:hidden; flex-shrink:0; display:flex; align-items:center; justify-content:center; color:#9aa6b2; font-size:12px; position:relative; }
.photo-box img { width:100%; height:100%; object-fit:cover; display:block; }
.section-title { display:flex; align-items:center; height:26px; background-color:var(--light-blue); border-radius:13px; margin-bottom:3.5mm; position:relative; padding-left:34px; }
.section-icon { position:absolute; left:0; top:50%; transform:translateY(-50%); width:26px; height:26px; background-color:var(--primary-blue); border-radius:50%; display:flex; align-items:center; justify-content:center; }
.section-icon::after { content:""; position:absolute; bottom:-2px; left:3px; width:0; height:0; border-top:6px solid var(--primary-blue); border-right:6px solid transparent; transform:rotate(15deg); }
.section-icon svg { width:14px; height:14px; fill:#fff; }
.section-title .zh { font-size:14.5px; font-weight:700; color:#1f2937; letter-spacing:.5px; }
.section-title .en { font-size:10.5px; color:var(--text-sub); margin-left:8px; letter-spacing:.5px; font-weight:500; }
.info-grid { display:grid; grid-template-columns:1fr 1.15fr; row-gap:7px; column-gap:16px; padding-left:2px; font-size:12.5px; line-height:1.5; }
.item { margin-bottom:2.8mm; break-inside:avoid; page-break-inside:avoid; }
.item:last-child { margin-bottom:0; }
.item-header { display:grid; grid-template-columns:1.1fr 1.2fr 1fr; align-items:center; font-size:13.5px; font-weight:700; color:#1f2937; margin-bottom:4px; }
.item-header .center { text-align:center; }
.item-header .right { text-align:right; }
.edu-detail { font-size:12.5px; line-height:1.7; color:var(--text-main); }
.bullet-list { list-style:none; padding-left:2px; }
.bullet-list li { position:relative; padding-left:14px; font-size:12.5px; line-height:1.65; margin-bottom:3px; text-align:justify; }
.bullet-list li::before { content:"•"; position:absolute; left:2px; top:0; color:#2c2c2c; font-weight:bold; }
.self-eval { font-size:12.5px; line-height:1.75; text-align:justify; color:var(--text-main); }
@page { size:A4; margin:0; }
@media print { body { background:none; padding:0; } .toolbar { display:none; } .resume-page { box-shadow:none; width:210mm; min-height:297mm; margin:0; } }
`

const ICONS = {
  person: '<svg viewBox="0 0 24 24"><path d="M12 12c2.7 0 4.8-2.1 4.8-4.8S14.7 2.4 12 2.4 7.2 4.5 7.2 7.2 9.3 12 12 12zm0 2.4c-3.2 0-9.6 1.6-9.6 4.8v2.4h19.2v-2.4c0-3.2-6.4-4.8-9.6-4.8z"/></svg>',
  edu: '<svg viewBox="0 0 24 24"><path d="M12 3L1 9l11 6 9-4.91V17h2V9L12 3zm-6 9.27V16c0 1.66 2.69 3 6 3s6-1.34 6-3v-3.73l-6 3.27-6-3.27z"/></svg>',
  skill: '<svg viewBox="0 0 24 24"><path d="M14 2H6c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/></svg>',
  project: '<svg viewBox="0 0 24 24"><path d="M12 7V3H2v18h20V7H12zM6 19H4v-2h2v2zm0-4H4v-2h2v2zm0-4H4V9h2v2zm0-4H4V5h2v2zm4 12H8v-2h2v2zm0-4H8v-2h2v2zm0-4H8V9h2v2zm0-4H8V5h2v2zm10 12h-8v-2h2v-2h-2v-2h2v-2h-2V9h8v10zm-2-8h-2v2h2v-2zm0 4h-2v2h2v-2z"/></svg>',
  award: '<svg viewBox="0 0 24 24"><path d="M19 5h-2V3H7v2H5c-1.1 0-2 .9-2 2v1c0 2.55 1.92 4.63 4.39 4.94.63 1.5 1.98 2.63 3.61 2.96V19H7v2h10v-2h-4v-3.1c1.63-.33 2.98-1.46 3.61-2.96C19.08 12.63 21 10.55 21 8V7c0-1.1-.9-2-2-2z"/></svg>',
  eval: '<svg viewBox="0 0 24 24"><path d="M1 21h4V9H1v12zm22-11c0-1.1-.9-2-2-2h-6.31l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L14.17 1 7.59 7.59C7.22 7.95 7 8.45 7 9v10c0 1.1.9 2 2 2h9c.83 0 1.54-.5 1.84-1.22l3.02-7.05c.09-.23.14-.47.14-1.73v-1z"/></svg>',
}

function esc(s) {
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

function sectionTitle(icon, zh, en) {
  return `<div class="section-title">
    <span class="section-icon">${icon}</span>
    <span class="zh">${zh}</span>
    <span class="en">${en}</span>
  </div>`
}

// d 结构：{ name, jobIntent, native, birth, phone, email, school, photo,
//          eduTime, eduMajor, eduGpa, eduCourses,
//          skills[], projects[{time,name,role,bullets[]}], achievements[], selfEval }
export function buildResumeHtml(d) {
  const photoHtml = d.photo
    ? `<img src="${d.photo}" alt="证件照" />`
    : '<span>证件照区域</span>'

  const skillsHtml = (d.skills || []).map((s) => `<li>${esc(s)}</li>`).join('')
  const projectsHtml = (d.projects || [])
    .map(
      (p) => `
    <div class="item">
      <div class="item-header">
        <span>${esc(p.time || '')}</span>
        <span class="center">${esc(p.name || '')}</span>
        <span class="right">${esc(p.role || '')}</span>
      </div>
      <ul class="bullet-list">${(p.bullets || []).map((b) => `<li>${esc(b)}</li>`).join('')}</ul>
    </div>`,
    )
    .join('')
  const achievementsHtml = (d.achievements || []).map((a) => `<li>${esc(a)}</li>`).join('')

  const gpaLine = d.eduGpa ? `<div>GPA：${esc(d.eduGpa)}</div>` : ''
  const coursesLine = d.eduCourses ? `<div>主修课程：${esc(d.eduCourses)}</div>` : ''

  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>个人简历</title>
  <style>${RESUME_CSS}</style>
</head>
<body>
  <div class="toolbar"><button onclick="window.print()">导出 / 打印 PDF</button></div>

  <div class="resume-page">
    <div class="left-ribbon-shadow"></div>
    <div class="left-ribbon"><span>PERSONAL RESUME</span></div>

    <header class="header">
      <h1>${esc(d.name || '个人简历')}</h1>
      <div class="job-intent">求职意向：${esc(d.jobIntent || '')}</div>
    </header>

    <section class="info-wrapper">
      <div class="info-left">
        ${sectionTitle(ICONS.person, '个人信息', 'PERSONAL INFORMATION')}
        <div class="info-grid">
          <div>姓名：${esc(d.name || '')}</div>
          <div>籍贯：${esc(d.native || '')}</div>
          <div>出生年月：${esc(d.birth || '')}</div>
          <div>毕业院校：${esc(d.school || '')}</div>
          <div>手机号码：${esc(d.phone || '')}</div>
          <div>邮箱：${esc(d.email || '')}</div>
        </div>
      </div>
      <div class="photo-box">${photoHtml}</div>
    </section>

    <section class="section">
      ${sectionTitle(ICONS.edu, '教育背景', 'EDUCATIONAL BACKGROUND')}
      <div class="item">
        <div class="item-header">
          <span>${esc(d.eduTime || '')}</span>
          <span class="center">${esc(d.school || '')}</span>
          <span class="right">${esc(d.eduMajor || '')}</span>
        </div>
        <div class="edu-detail">${gpaLine}${coursesLine}</div>
      </div>
    </section>

    <section class="section">
      ${sectionTitle(ICONS.skill, '专业技能', 'PROFESSIONAL SKILLS')}
      <ul class="bullet-list">${skillsHtml}</ul>
    </section>

    <section class="section">
      ${sectionTitle(ICONS.project, '项目经历', 'PROJECT EXPERIENCE')}
      ${projectsHtml}
    </section>

    <section class="section">
      ${sectionTitle(ICONS.award, '荣誉与成果', 'HONORS & ACHIEVEMENTS')}
      <ul class="bullet-list">${achievementsHtml}</ul>
    </section>

    <section class="section">
      ${sectionTitle(ICONS.eval, '自我评价', 'SELF-EVALUATION')}
      <p class="self-eval">${esc(d.selfEval || '')}</p>
    </section>
  </div>
</body>
</html>`
}

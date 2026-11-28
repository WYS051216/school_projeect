"""职迹 · 后端入口（FastAPI）。

核心功能：文件夹树（笔记 / 项目经历两个区）+ 文档 + 整个文件夹上传（保持目录结构）。
"""
import hashlib
import json
import random
import re
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, or_, text
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, get_db
from ai import (
    analyze_gap,
    answer_from_snippets,
    evaluate_interview_answer,
    extract_abilities,
    get_api_key,
    generate_full_resume,
    generate_interview_question,
    generate_interview_report,
    generate_quiz,
    generate_resume_skills,
    generate_study_plan,
    grade_answer,
    key_source,
    MODEL,
    set_user_api_key,
)
from models import (
    Ability,
    Document,
    Folder,
    GapAnalysis,
    InterviewSession,
    InterviewTurn,
    ResumeProfile,
    Setting,
    StudyTask,
)
from schemas import (
    AbilityBatchConfirm,
    AbilityCreate,
    AbilityBatchDelete,
    AbilityOut,
    AbilityUpdate,
    AskRequest,
    DocumentCreate,
    DocumentOut,
    DocumentUpdate,
    ExtractAbilitiesRequest,
    ExtractFolderRequest,
    FolderCreate,
    FolderOut,
    FolderUpdate,
    GapAnalysisRequest,
    GenerateFullResumeRequest,
    GenerateResumeSkillsRequest,
    GenerateStudyPlanRequest,
    InterviewAnswerIn,
    InterviewCreate,
    InterviewDetailOut,
    InterviewSessionOut,
    InterviewTurnOut,
    QuizGenerateRequest,
    QuizGradeRequest,
    ResumeProfileIn,
    ResumeProfileOut,
    SettingsIn,
    SettingsOut,
    StudyTaskCreate,
    StudyTaskOut,
    StudyTaskUpdate,
    UploadFolderRequest,
)

Base.metadata.create_all(bind=engine)


def _ensure_study_task_columns() -> None:
    """为已有数据库补齐任务状态字段，并把旧完成状态回填。"""
    columns = {
        column["name"]
        for column in inspect(engine).get_columns("study_tasks")
    }
    with engine.begin() as connection:
        if "status" not in columns:
            connection.execute(
                text(
                    "ALTER TABLE study_tasks "
                    "ADD COLUMN status VARCHAR(10) NOT NULL DEFAULT 'todo'"
                )
            )
        if "priority" not in columns:
            connection.execute(
                text(
                    "ALTER TABLE study_tasks "
                    "ADD COLUMN priority VARCHAR(10) NOT NULL DEFAULT 'medium'"
                )
            )
        connection.execute(
            text(
                "UPDATE study_tasks SET status='done' "
                "WHERE done=1 AND status<>'done'"
            )
        )


_ensure_study_task_columns()

_ERRORS = deque(maxlen=20)  # 最近的 5xx 记录，供运行状态页查看


def _seed(db: Session) -> None:
    """首次启动写入一个示例文件夹 + 一篇示例文档，便于理解结构。"""
    if db.query(Folder).count() > 0:
        return
    folder = Folder(name="示例笔记", parent_id=None, kind="note")
    db.add(folder)
    db.flush()
    db.add(
        Document(
            folder_id=folder.id,
            title="欢迎.md",
            content="""# 欢迎使用职迹

把本地文件夹上传到左侧，你的 Markdown 笔记会按原目录结构归纳好。

之后 AI 会读取这些归纳好的笔记，分析你的能力与目标岗位的差距，并给出成长路线。
""",
        )
    )
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = SessionLocal()
    try:
        saved_key = db.get(Setting, "deepseek_api_key")
        set_user_api_key(saved_key.value if saved_key else "")
        _seed(db)
    finally:
        db.close()
    yield


app = FastAPI(title="职迹 · 求职能力分析与学习规划平台", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "zhiji-backend"}


# ---------- 文件夹 ----------
@app.get("/api/folders", response_model=List[FolderOut])
def list_folders(kind: str = "note", db: Session = Depends(get_db)):
    return db.query(Folder).filter(Folder.kind == kind).order_by(Folder.id).all()


@app.post("/api/folders", response_model=FolderOut, status_code=201)
def create_folder(payload: FolderCreate, db: Session = Depends(get_db)):
    folder = Folder(**payload.model_dump())
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return folder


@app.put("/api/folders/{folder_id}", response_model=FolderOut)
def update_folder(folder_id: int, payload: FolderUpdate, db: Session = Depends(get_db)):
    folder = db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="文件夹不存在")
    folder.name = payload.name
    db.commit()
    db.refresh(folder)
    return folder


def _delete_folder_recursive(db: Session, folder: Folder) -> None:
    children = db.query(Folder).filter(Folder.parent_id == folder.id).all()
    for child in children:
        _delete_folder_recursive(db, child)
    db.query(Document).filter(Document.folder_id == folder.id).delete()
    db.delete(folder)


@app.delete("/api/folders/{folder_id}", status_code=204)
def delete_folder(folder_id: int, db: Session = Depends(get_db)):
    folder = db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="文件夹不存在")
    _delete_folder_recursive(db, folder)
    db.commit()
    return None


# ---------- 文档 ----------
@app.get("/api/folders/{folder_id}/documents", response_model=List[DocumentOut])
def list_documents(folder_id: int, db: Session = Depends(get_db)):
    return (
        db.query(Document)
        .filter(Document.folder_id == folder_id)
        .order_by(Document.title)
        .all()
    )


@app.get("/api/folders/{folder_id}/documents/recursive")
def list_documents_recursive(folder_id: int, db: Session = Depends(get_db)):
    """递归返回某文件夹（含所有子文件夹）下的全部文档，附所属文件夹名。"""
    folder = db.get(Folder, folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="文件夹不存在")
    docs = _collect_docs_recursive(db, folder_id)
    results = []
    for d in docs:
        f = db.get(Folder, d.folder_id)
        results.append(
            {
                "id": d.id,
                "title": d.title,
                "folder_id": d.folder_id,
                "folder_name": f.name if f else "",
                "doc_type": d.doc_type,
                "description": d.description or "",
                # 图片文档带 base64 用于缩略图展示，文本文档不返回正文
                "content": d.content if d.doc_type == "image" else "",
            }
        )
    return results


@app.get("/api/documents/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


@app.post("/api/documents", response_model=DocumentOut, status_code=201)
def create_document(payload: DocumentCreate, db: Session = Depends(get_db)):
    doc = Document(**payload.model_dump())
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@app.put("/api/documents/{doc_id}", response_model=DocumentOut)
def update_document(doc_id: int, payload: DocumentUpdate, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(doc, key, value)
    db.commit()
    db.refresh(doc)
    return doc


@app.delete("/api/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    db.delete(doc)
    db.commit()
    return None


# ---------- 全局搜索 ----------
@app.get("/api/search")
def search_documents(q: str = "", db: Session = Depends(get_db)):
    """按标题或正文关键词搜索文档，返回文档及其所属文件夹信息。"""
    q = q.strip()
    if not q:
        return []
    like = f"%{q}%"
    rows = (
        db.query(Document, Folder)
        .join(Folder, Document.folder_id == Folder.id)
        .filter(or_(Document.title.ilike(like), Document.content.ilike(like)))
        .order_by(Document.id.desc())
        .limit(20)
        .all()
    )
    results = []
    for doc, folder in rows:
        content = doc.content or ""
        idx = content.lower().find(q.lower())
        if idx < 0:
            snippet = content[:60]
        else:
            start = max(0, idx - 20)
            snippet = content[start : start + 80]
        results.append(
            {
                "id": doc.id,
                "title": doc.title,
                "folder_id": folder.id,
                "folder_name": folder.name,
                "kind": folder.kind,
                "snippet": snippet,
            }
        )
    return results


# ---------- 上传整个文件夹 ----------
@app.post("/api/upload-folder")
def upload_folder(payload: UploadFolderRequest, db: Session = Depends(get_db)):
    """根据前端传来的 [相对路径, 内容] 列表，重建目录结构并落库。

    例如 path = "算法/排序/快排.md" → 建文件夹 算法 → 排序 → 文档 快排.md。
    """
    folders_created = 0
    docs_created = 0
    max_chars = 20 * 1024 * 1024
    for item in payload.files:
        if len(item.content or "") > max_chars:
            raise HTTPException(status_code=413, detail=f"文件过大：{item.path}（上限约 20 MB）")
        parts = [p for p in item.path.replace("\\", "/").split("/") if p]
        if not parts:
            continue
        # 逐级查找或创建文件夹
        parent_id = None
        for name in parts[:-1]:
            folder = (
                db.query(Folder)
                .filter(Folder.name == name, Folder.parent_id == parent_id, Folder.kind == payload.kind)
                .first()
            )
            if not folder:
                folder = Folder(name=name, parent_id=parent_id, kind=payload.kind)
                db.add(folder)
                db.flush()
                folders_created += 1
            parent_id = folder.id
        if parent_id is None:
            # 理论上不会发生（上传文件夹时路径至少含文件夹名）
            continue
        ext = parts[-1].rsplit(".", 1)[-1].lower() if "." in parts[-1] else ""
        doc_type = "image" if ext in {"jpg", "jpeg", "png", "gif", "bmp", "webp"} else "text"
        db.add(Document(folder_id=parent_id, title=parts[-1], content=item.content, doc_type=doc_type, tags=[]))
        docs_created += 1
    db.commit()
    return {"folders_created": folders_created, "documents_created": docs_created}


# ---------- 能力证据 ----------
def _extract_and_save(db: Session, docs: list, material_kind: str = "note"):
    """分批调用大模型抽取能力证据（每批最多 15 篇），落库并返回 Ability 列表。

    多批时并发发出（最多 3 个），避免一批批排队等待。
    """
    batch_size = 15
    batches = [docs[i : i + batch_size] for i in range(0, len(docs), batch_size)]
    all_items = []
    if len(batches) == 1:
        try:
            all_items = extract_abilities(batches[0], material_kind)
        except RuntimeError as e:
            raise HTTPException(status_code=502, detail=str(e))
    else:
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = [pool.submit(extract_abilities, b, material_kind) for b in batches]
            for f in futures:
                try:
                    all_items.extend(f.result())
                except RuntimeError as e:
                    raise HTTPException(status_code=502, detail=str(e))

    saved = []
    for item in all_items:
        ability = Ability(
            kind=item["kind"],
            name=item["name"],
            description=item["description"],
            source=item["source"] or None,
            confirmed=False,
        )
        db.add(ability)
        saved.append(ability)
    db.commit()
    for a in saved:
        db.refresh(a)
    return saved


def _doc_to_ai(doc):
    """把文档转成 AI 输入：图片文档用描述文字（无描述则用标题），文本文档用正文。"""
    if doc.doc_type == "image":
        text = (doc.description or "").strip() or doc.title
    else:
        text = doc.content or ""
    return {"title": doc.title, "content": text}


def _collect_docs_recursive(db: Session, folder_id: int) -> list:
    """递归收集某文件夹及其所有子文件夹下的文档。"""
    docs = list(db.query(Document).filter(Document.folder_id == folder_id).all())
    children = db.query(Folder).filter(Folder.parent_id == folder_id).all()
    for child in children:
        docs.extend(_collect_docs_recursive(db, child.id))
    return docs


@app.post("/api/extract-abilities", response_model=List[AbilityOut])
def extract_abilities_endpoint(payload: ExtractAbilitiesRequest, db: Session = Depends(get_db)):
    """根据用户勾选的文档，调用大模型抽取能力证据并落库。"""
    _require_ai(db)
    docs = []
    material_kind = "note"
    for doc_id in payload.document_ids:
        doc = db.get(Document, doc_id)
        if not doc:
            continue
        docs.append(_doc_to_ai(doc))
        folder = db.get(Folder, doc.folder_id)
        if folder and folder.kind in ("project", "achievement"):
            material_kind = folder.kind
    if not docs:
        raise HTTPException(status_code=400, detail="未选择任何有效文档")
    return _extract_and_save(db, docs, material_kind)


@app.post("/api/extract-folder", response_model=List[AbilityOut])
def extract_folder_endpoint(payload: ExtractFolderRequest, db: Session = Depends(get_db)):
    """抽取某个文件夹（含其所有子文件夹）下的全部文档。"""
    _require_ai(db)
    folder = db.get(Folder, payload.folder_id)
    if not folder:
        raise HTTPException(status_code=404, detail="文件夹不存在")

    collected = _collect_docs_recursive(db, payload.folder_id)
    if not collected:
        raise HTTPException(status_code=400, detail="该文件夹下没有文档")

    docs = [_doc_to_ai(d) for d in collected]
    return _extract_and_save(db, docs, folder.kind)


@app.post("/api/abilities", response_model=AbilityOut, status_code=201)
def create_ability(payload: AbilityCreate, db: Session = Depends(get_db)):
    """手动新增一条能力证据（不经过 AI，秒出）。"""
    ability = Ability(**payload.model_dump())
    db.add(ability)
    db.commit()
    db.refresh(ability)
    return ability


@app.get("/api/abilities", response_model=List[AbilityOut])
def list_abilities(db: Session = Depends(get_db)):
    return db.query(Ability).order_by(Ability.id.desc()).all()


@app.put("/api/abilities/{ability_id}", response_model=AbilityOut)
def update_ability(ability_id: int, payload: AbilityUpdate, db: Session = Depends(get_db)):
    ability = db.get(Ability, ability_id)
    if not ability:
        raise HTTPException(status_code=404, detail="能力证据不存在")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(ability, key, value)
    db.commit()
    db.refresh(ability)
    return ability


@app.delete("/api/abilities/{ability_id}", status_code=204)
def delete_ability(ability_id: int, db: Session = Depends(get_db)):
    ability = db.get(Ability, ability_id)
    if not ability:
        raise HTTPException(status_code=404, detail="能力证据不存在")
    db.delete(ability)
    db.commit()
    return None


@app.post("/api/abilities/batch-delete", status_code=204)
def batch_delete_abilities(payload: AbilityBatchDelete, db: Session = Depends(get_db)):
    if not payload.ids:
        raise HTTPException(status_code=400, detail="未选择任何能力")
    db.query(Ability).filter(Ability.id.in_(payload.ids)).delete(synchronize_session=False)
    db.commit()
    return None


@app.post("/api/abilities/batch-confirm", status_code=204)
def batch_confirm_abilities(payload: AbilityBatchConfirm, db: Session = Depends(get_db)):
    if not payload.ids:
        raise HTTPException(status_code=400, detail="未选择任何能力")
    db.query(Ability).filter(Ability.id.in_(payload.ids)).update(
        {Ability.confirmed: payload.confirmed}, synchronize_session=False
    )
    db.commit()
    return None


# ---------- 写进简历：专业技能栏目 ----------
@app.post("/api/generate-resume-skills")
def generate_resume_skills_endpoint(payload: GenerateResumeSkillsRequest, db: Session = Depends(get_db)):
    """根据用户勾选的能力 + 目标岗位，生成简历「专业技能」栏目文本。"""
    _require_ai(db)
    if not payload.ability_ids:
        raise HTTPException(status_code=400, detail="未选择任何能力")

    abilities = []
    for aid in payload.ability_ids:
        a = db.get(Ability, aid)
        if a:
            abilities.append({"name": a.name, "description": a.description, "kind": a.kind})
    if not abilities:
        raise HTTPException(status_code=400, detail="选中的能力不存在或已被删除")

    target = (payload.target_position or "").strip()
    if not target:
        raise HTTPException(status_code=400, detail="请填写目标岗位")

    try:
        content = generate_resume_skills(abilities, target)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    return {"content": content, "target_position": target}


# ---------- 完整简历生成 ----------
@app.post("/api/generate-full-resume")
def generate_full_resume_endpoint(payload: GenerateFullResumeRequest, db: Session = Depends(get_db)):
    """根据用户基本信息 + 勾选的能力 + 目标岗位，生成完整简历（Markdown）。"""
    _require_ai(db)
    if not payload.ability_ids:
        raise HTTPException(status_code=400, detail="未选择任何能力")

    abilities = []
    for aid in payload.ability_ids:
        a = db.get(Ability, aid)
        if a:
            abilities.append({"name": a.name, "description": a.description, "kind": a.kind})
    if not abilities:
        raise HTTPException(status_code=400, detail="选中的能力不存在或已被删除")

    target = (payload.target_position or "").strip()

    try:
        result = generate_full_resume(abilities, target)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    return {"target_position": target, **result}


# ---------- 学习任务 ----------
@app.post("/api/tasks", response_model=List[StudyTaskOut], status_code=201)
def create_tasks(payload: List[StudyTaskCreate], db: Session = Depends(get_db)):
    """批量保存学习任务（任务名 / 对应差距项 / 预期产出 / 完成状态）。"""
    if not payload:
        raise HTTPException(status_code=400, detail="任务列表为空")
    tasks = []
    for item in payload:
        data = item.model_dump()
        status = data.pop("status") or ("done" if data["done"] else "todo")
        data["status"] = status
        data["done"] = status == "done"
        tasks.append(StudyTask(**data))
    db.add_all(tasks)
    db.commit()
    for t in tasks:
        db.refresh(t)
    return tasks


@app.get("/api/tasks", response_model=List[StudyTaskOut])
def list_tasks(db: Session = Depends(get_db)):
    """查询当前用户所有已保存的学习任务。"""
    return db.query(StudyTask).order_by(StudyTask.id.desc()).all()


@app.put("/api/tasks/{task_id}", response_model=StudyTaskOut)
def update_task(task_id: int, payload: StudyTaskUpdate, db: Session = Depends(get_db)):
    """更新单个任务（主要用于勾选/取消勾选完成状态）。"""
    task = db.get(StudyTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    changes = payload.model_dump(exclude_unset=True)
    if "status" in changes:
        status = changes.pop("status")
        if status is not None:
            task.status = status
            task.done = status == "done"
    elif "done" in changes:
        done = changes.pop("done")
        if done is not None:
            task.done = done
            task.status = "done" if done else "todo"
    for key, value in changes.items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


@app.delete("/api/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db)):
    """删除单个学习任务。"""
    task = db.get(StudyTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    db.delete(task)
    db.commit()
    return None


# ---------- 简历个人信息 ----------
@app.get("/api/resume-profile", response_model=Optional[ResumeProfileOut])
def get_resume_profile(db: Session = Depends(get_db)):
    """获取已保存的简历个人信息（单用户，无记录时返回 null）。"""
    return db.query(ResumeProfile).first()


@app.put("/api/resume-profile", response_model=ResumeProfileOut)
def save_resume_profile(payload: ResumeProfileIn, db: Session = Depends(get_db)):
    """保存 / 更新简历个人信息（单用户 upsert）。"""
    profile = db.query(ResumeProfile).first()
    if not profile:
        profile = ResumeProfile(**payload.model_dump())
        db.add(profile)
    else:
        for key, value in payload.model_dump().items():
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile


# ---------- AI 调用授权 ----------
def _ai_enabled(db: Session) -> bool:
    row = db.get(Setting, "ai_enabled")
    return True if row is None else row.value != "0"


def _require_ai(db: Session) -> None:
    if not _ai_enabled(db):
        raise HTTPException(status_code=403, detail="已关闭 AI 授权，请在「设置」页开启后再试")


@app.get("/api/settings", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db)):
    return SettingsOut(
        ai_enabled=_ai_enabled(db),
        api_key_configured=bool(get_api_key()),
        api_key_source=key_source(),
    )


@app.put("/api/settings", response_model=SettingsOut)
def update_settings(payload: SettingsIn, db: Session = Depends(get_db)):
    if payload.clear_api_key:
        key_row = db.get(Setting, "deepseek_api_key")
        if key_row:
            db.delete(key_row)
        set_user_api_key("")
    elif payload.api_key is not None:
        api_key = payload.api_key.strip()
        if not api_key:
            raise HTTPException(status_code=400, detail="API Key 不能为空")
        if len(api_key) > 190:
            raise HTTPException(status_code=400, detail="API Key 长度不合法")
        key_row = db.get(Setting, "deepseek_api_key")
        if key_row:
            key_row.value = api_key
        else:
            db.add(Setting(key="deepseek_api_key", value=api_key))
        set_user_api_key(api_key)

    if payload.ai_enabled is not None:
        row = db.get(Setting, "ai_enabled")
        value = "1" if payload.ai_enabled else "0"
        if row:
            row.value = value
        else:
            db.add(Setting(key="ai_enabled", value=value))
    db.commit()
    return get_settings(db)


# ---------- 岗位差距分析 ----------
@app.post("/api/gap-analysis")
def gap_analysis_endpoint(payload: GapAnalysisRequest, db: Session = Depends(get_db)):
    """把 JD 与已确认能力逐项比对；相同输入直接复用已保存报告。"""
    jd = (payload.jd_text or "").strip()
    if not jd:
        raise HTTPException(status_code=400, detail="请填写岗位描述")
    target_position = (payload.target_position or "").strip()

    abilities = (
        db.query(Ability)
        .filter(Ability.confirmed.is_(True))
        .order_by(Ability.id)
        .all()
    )
    if not abilities:
        raise HTTPException(status_code=400, detail="还没有已确认的能力证据，请先在「能力证据」页确认至少一条")

    items = [
        {
            "name": a.name,
            "description": a.description or "",
            "source": a.source or "",
        }
        for a in abilities[:100]
    ]
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "model": MODEL,
                "target_position": target_position,
                "jd_text": jd,
                "abilities": items,
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    saved = (
        db.query(GapAnalysis)
        .filter(GapAnalysis.fingerprint == fingerprint)
        .order_by(GapAnalysis.id.desc())
        .first()
    )
    if saved and not payload.force_refresh:
        return {
            **(saved.report or {}),
            "cached": True,
            "analysis_id": saved.id,
            "ability_count": len(saved.ability_snapshot or []),
            "analyzed_at": saved.created_at,
        }

    _require_ai(db)
    try:
        report = analyze_gap(jd, items)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    saved = GapAnalysis(
        target_position=target_position,
        jd_text=jd,
        fingerprint=fingerprint,
        ability_snapshot=items,
        report=report,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return {
        **report,
        "cached": False,
        "analysis_id": saved.id,
        "ability_count": len(items),
        "analyzed_at": saved.created_at,
    }


@app.get("/api/gap-analyses")
def list_gap_analyses(limit: int = 30, db: Session = Depends(get_db)):
    """已保存的岗位分析历史。"""
    limit = max(1, min(limit, 100))
    rows = (
        db.query(GapAnalysis)
        .order_by(GapAnalysis.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": row.id,
            "target_position": row.target_position,
            "jd_text": row.jd_text,
            "report": row.report,
            "ability_count": len(row.ability_snapshot or []),
            "created_at": row.created_at,
        }
        for row in rows
    ]


# ---------- 学习计划生成 ----------
@app.post("/api/generate-study-plan")
def generate_study_plan_endpoint(payload: GenerateStudyPlanRequest, db: Session = Depends(get_db)):
    """根据差距报告生成分阶段学习计划（不落库，由前端确认后再保存）。"""
    _require_ai(db)
    report = payload.report or {}
    if not (report.get("weak") or report.get("missing")):
        raise HTTPException(status_code=400, detail="差距报告中没有需要补足的项目")
    try:
        stages = generate_study_plan(report, (payload.target_position or "").strip())
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"stages": stages}


# ---------- 面试自测 ----------
def _get_interview_session(db: Session, session_id: int) -> InterviewSession:
    session = db.get(InterviewSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="面试记录不存在")
    return session


def _turn_ai_data(turn: InterviewTurn) -> dict:
    return {
        "kind": turn.kind,
        "position": turn.position,
        "question": turn.question,
        "answer": turn.answer,
        "evaluation": turn.evaluation,
    }


@app.post("/api/interviews", response_model=InterviewSessionOut, status_code=201)
def create_interview(payload: InterviewCreate, db: Session = Depends(get_db)):
    """创建面试并快照当前已确认能力，题目在实际答题时逐题生成。"""
    _require_ai(db)
    target = payload.target_position.strip()
    jd = payload.jd_text.strip()
    if not target or not jd:
        raise HTTPException(status_code=400, detail="目标岗位和岗位描述不能为空")

    abilities = (
        db.query(Ability)
        .filter(Ability.confirmed.is_(True))
        .order_by(Ability.id)
        .all()
    )
    if not abilities:
        raise HTTPException(status_code=400, detail="还没有已确认的能力证据，请先在「能力证据」页确认")

    session = InterviewSession(
        target_position=target,
        jd_text=jd,
        focus=payload.focus,
        question_count=payload.question_count,
        status="active",
        ability_snapshot=[
            {
                "id": a.id,
                "kind": a.kind,
                "name": a.name,
                "description": a.description,
                "source": a.source or "",
            }
            for a in abilities
        ],
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@app.get("/api/interviews", response_model=List[InterviewSessionOut])
def list_interviews(limit: int = 30, db: Session = Depends(get_db)):
    """面试历史，同时供配置页复用最近使用过的 JD。"""
    limit = max(1, min(limit, 100))
    return (
        db.query(InterviewSession)
        .order_by(InterviewSession.id.desc())
        .limit(limit)
        .all()
    )


@app.get("/api/interviews/{session_id}", response_model=InterviewDetailOut)
def get_interview(session_id: int, db: Session = Depends(get_db)):
    session = _get_interview_session(db, session_id)
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.session_id == session_id)
        .order_by(InterviewTurn.id)
        .all()
    )
    return {"session": session, "turns": turns}


@app.post(
    "/api/interviews/{session_id}/next-question",
    response_model=InterviewTurnOut,
    status_code=201,
)
def next_interview_question(session_id: int, db: Session = Depends(get_db)):
    """生成下一道主问题；已有未答问题则直接返回，避免重复调用。"""
    session = _get_interview_session(db, session_id)
    if session.status != "active":
        raise HTTPException(status_code=400, detail="本次面试已经结束")
    _require_ai(db)

    main_turns = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.session_id == session_id,
            InterviewTurn.kind == "main",
        )
        .order_by(InterviewTurn.position)
        .all()
    )
    pending = next((t for t in main_turns if t.answered_at is None), None)
    if pending:
        return pending
    if len(main_turns) >= session.question_count:
        raise HTTPException(status_code=400, detail="全部题目已经作答，请生成面试复盘")

    try:
        generated = generate_interview_question(
            session.jd_text,
            session.target_position,
            session.focus,
            session.ability_snapshot,
            previous_turns=[_turn_ai_data(t) for t in main_turns],
        )
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    turn = InterviewTurn(
        session_id=session.id,
        kind="main",
        position=len(main_turns) + 1,
        question=generated["question"],
        evidence=generated["evidence"],
    )
    db.add(turn)
    db.commit()
    db.refresh(turn)
    return turn


@app.post(
    "/api/interviews/{session_id}/turns/{turn_id}/answer",
    response_model=InterviewTurnOut,
)
def answer_interview_question(
    session_id: int,
    turn_id: int,
    payload: InterviewAnswerIn,
    db: Session = Depends(get_db),
):
    """提交主问题或追问的回答，并保存本轮点评。"""
    session = _get_interview_session(db, session_id)
    if session.status != "active":
        raise HTTPException(status_code=400, detail="本次面试已经结束")
    turn = db.get(InterviewTurn, turn_id)
    if not turn or turn.session_id != session_id:
        raise HTTPException(status_code=404, detail="面试题不存在")

    answer = payload.answer.strip()
    if not answer:
        raise HTTPException(status_code=400, detail="回答不能为空")
    if turn.answered_at is not None:
        if turn.answer == answer:
            return turn
        raise HTTPException(status_code=400, detail="这道题已经提交过回答")
    _require_ai(db)

    try:
        evaluation = evaluate_interview_answer(
            turn.question,
            answer,
            session.jd_text,
            session.target_position,
            session.focus,
            session.ability_snapshot,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    turn.answer = answer
    turn.evaluation = evaluation
    turn.answered_at = datetime.utcnow()
    db.commit()
    db.refresh(turn)
    return turn


@app.post(
    "/api/interviews/{session_id}/turns/{turn_id}/followup",
    response_model=InterviewTurnOut,
    status_code=201,
)
def create_interview_followup(
    session_id: int,
    turn_id: int,
    db: Session = Depends(get_db),
):
    """针对回答较浅的主问题生成一道追问，每题最多追问一次。"""
    session = _get_interview_session(db, session_id)
    if session.status != "active":
        raise HTTPException(status_code=400, detail="本次面试已经结束")
    parent = db.get(InterviewTurn, turn_id)
    if not parent or parent.session_id != session_id or parent.kind != "main":
        raise HTTPException(status_code=404, detail="主问题不存在")
    if parent.answered_at is None or not parent.evaluation:
        raise HTTPException(status_code=400, detail="请先提交这道题的回答")

    existing = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.session_id == session_id,
            InterviewTurn.parent_turn_id == parent.id,
        )
        .first()
    )
    if existing:
        return existing
    if not parent.evaluation.get("should_followup"):
        raise HTTPException(status_code=400, detail="当前回答不需要继续追问")
    _require_ai(db)

    try:
        generated = generate_interview_question(
            session.jd_text,
            session.target_position,
            session.focus,
            session.ability_snapshot,
            followup_context=_turn_ai_data(parent),
        )
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    turn = InterviewTurn(
        session_id=session.id,
        parent_turn_id=parent.id,
        kind="followup",
        position=1,
        question=generated["question"],
        evidence=generated["evidence"],
    )
    db.add(turn)
    db.commit()
    db.refresh(turn)
    return turn


@app.post("/api/interviews/{session_id}/complete", response_model=InterviewSessionOut)
def complete_interview(session_id: int, db: Session = Depends(get_db)):
    """全部主问题和追问答完后生成综合复盘。"""
    session = _get_interview_session(db, session_id)
    if session.status == "completed" and session.report:
        return session
    if session.status != "active":
        raise HTTPException(status_code=400, detail="本次面试不能生成复盘")

    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.session_id == session_id)
        .order_by(InterviewTurn.id)
        .all()
    )
    main_turns = [t for t in turns if t.kind == "main"]
    if len(main_turns) != session.question_count:
        raise HTTPException(status_code=400, detail="核心题目尚未全部生成")
    if any(t.answered_at is None for t in turns):
        raise HTTPException(status_code=400, detail="还有未完成的回答")
    _require_ai(db)

    try:
        report = generate_interview_report(
            session.target_position,
            session.jd_text,
            session.focus,
            [_turn_ai_data(t) for t in turns],
        )
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    session.report = report
    session.status = "completed"
    session.completed_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    return session


# ---------- 个人成长看板 ----------
ABILITY_RADAR_DIMENSIONS = [
    ("编程语言", ("c++", "c语言", "python", "java", "javascript", "typescript", "golang", "rust", "c#", "php", "编程语言")),
    ("后端与框架", ("fastapi", "flask", "django", "spring", "node", "express", "vue", "react", "后端", "服务端", "框架", "接口设计")),
    ("数据结构与算法", ("数据结构", "算法", "排序", "查找", "动态规划", "二叉树", "图论", "复杂度", "leetcode")),
    ("数据库与缓存", ("mysql", "redis", "sqlite", "postgresql", "mongodb", "数据库", "缓存", "sql")),
    ("操作系统与网络并发", ("linux", "操作系统", "进程", "线程", "协程", "并发", "socket", "tcp", "udp", "http", "网络编程", "io复用", "内存管理", "文件系统")),
    ("工程工具与部署", ("git", "docker", "kubernetes", "k8s", "nginx", "ci/cd", "cmake", "makefile", "gdb", "shell", "命令行", "部署", "测试", "调试")),
    ("项目与架构实践", ("项目", "架构", "设计模式", "微服务", "分布式", "性能优化", "高并发", "系统设计", "工程实践")),
    ("成果与综合能力", ("成果", "奖项", "证书", "竞赛", "奖学金", "蓝桥杯", "acm", "荣誉")),
]


def _dashboard_ability_radar(db: Session) -> dict:
    abilities = db.query(Ability).filter(Ability.confirmed.is_(True)).all()
    values = [0] * len(ABILITY_RADAR_DIMENSIONS)
    matched = 0
    for ability in abilities:
        text = f"{ability.name} {ability.description}".lower()
        hit = False
        for index, (_, keywords) in enumerate(ABILITY_RADAR_DIMENSIONS):
            if any(keyword in text for keyword in keywords):
                values[index] += 1
                hit = True
        if ability.kind == "project" and not any(
            keyword in text for keyword in ABILITY_RADAR_DIMENSIONS[6][1]
        ):
            values[6] += 1
            hit = True
        if ability.kind == "achievement" and not any(
            keyword in text for keyword in ABILITY_RADAR_DIMENSIONS[7][1]
        ):
            values[7] += 1
            hit = True
        if hit:
            matched += 1
    return {
        "categories": [label for label, _ in ABILITY_RADAR_DIMENSIONS],
        "values": values,
        "total_abilities": len(abilities),
        "matched_abilities": matched,
    }


@app.get("/api/dashboard/stats")
def dashboard_stats(db: Session = Depends(get_db)):
    """一次性返回个人成长看板所需的全部聚合数据。"""
    document_count = db.query(Document).count()
    ability_radar = _dashboard_ability_radar(db)

    tasks = db.query(StudyTask).order_by(StudyTask.id).all()
    status_counts = {"todo": 0, "doing": 0, "done": 0}
    for task in tasks:
        status = task.status if task.status in status_counts else "todo"
        status_counts[status] += 1
    task_total = len(tasks)
    completion_rate = (
        round(status_counts["done"] * 100 / task_total, 1)
        if task_total
        else 0
    )

    priority_rank = {"high": 3, "medium": 2, "low": 1}
    pending = [task for task in tasks if task.status != "done"]
    pending.sort(
        key=lambda task: (
            priority_rank.get(task.priority, 2),
            task.created_at or datetime.min,
        ),
        reverse=True,
    )

    sessions = db.query(InterviewSession).order_by(InterviewSession.id).all()
    scores = []
    for session in sessions:
        report = session.report
        if isinstance(report, str):
            try:
                report = json.loads(report)
            except json.JSONDecodeError:
                report = None
        if not isinstance(report, dict):
            continue
        try:
            score = int(report.get("overall_score"))
        except (TypeError, ValueError):
            continue
        scores.append((score, session))
    scores.sort(
        key=lambda item: (
            item[1].completed_at or item[1].created_at or datetime.min,
            item[1].id,
        )
    )
    average_score = (
        round(sum(score for score, _ in scores) / len(scores), 1)
        if scores
        else None
    )
    interview_trend = [
        {
            "session_id": session.id,
            "date": (
                session.completed_at or session.created_at
            ).date().isoformat(),
            "score": score,
            "target_position": session.target_position,
        }
        for score, session in scores[-20:]
    ]

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "summary": {
            "documents": document_count,
            "confirmed_abilities": ability_radar["total_abilities"],
            "task_total": task_total,
            "task_done": status_counts["done"],
            "task_completion_rate": completion_rate,
            "interview_total": len(sessions),
            "interview_completed": sum(
                1 for session in sessions if session.status == "completed"
            ),
            "interview_average_score": average_score,
        },
        "ability_radar": ability_radar,
        "task_progress": {
            **status_counts,
            "total": task_total,
            "completion_rate": completion_rate,
        },
        "pending_tasks": [
            {
                "id": task.id,
                "title": task.title,
                "requirement": task.requirement,
                "output": task.output,
                "status": task.status,
                "priority": task.priority,
                "created_at": task.created_at,
            }
            for task in pending[:5]
        ],
        "interview_trend": interview_trend,
    }


# ---------- 资料导出与删除 ----------
@app.get("/api/export-data")
def export_data(db: Session = Depends(get_db)):
    """导出全部个人资料（JSON）：材料、能力证据、学习任务、简历信息。"""
    profile = db.query(ResumeProfile).first()
    return {
        "exported_at": datetime.utcnow().isoformat(),
        "folders": [
            {"id": f.id, "name": f.name, "parent_id": f.parent_id, "kind": f.kind}
            for f in db.query(Folder).order_by(Folder.id).all()
        ],
        "documents": [
            {
                "id": d.id,
                "folder_id": d.folder_id,
                "title": d.title,
                "doc_type": d.doc_type,
                "description": d.description,
                "content": d.content,
            }
            for d in db.query(Document).order_by(Document.id).all()
        ],
        "abilities": [
            {
                "kind": a.kind,
                "name": a.name,
                "description": a.description,
                "source": a.source,
                "confirmed": a.confirmed,
            }
            for a in db.query(Ability).order_by(Ability.id).all()
        ],
        "study_tasks": [
            {
                "title": t.title,
                "requirement": t.requirement,
                "output": t.output,
                "done": t.done,
                "status": t.status,
                "priority": t.priority,
            }
            for t in db.query(StudyTask).order_by(StudyTask.id).all()
        ],
        "gap_analyses": [
            {
                "target_position": row.target_position,
                "jd_text": row.jd_text,
                "ability_snapshot": row.ability_snapshot,
                "report": row.report,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in db.query(GapAnalysis).order_by(GapAnalysis.id).all()
        ],
        "interviews": [
            {
                "id": session.id,
                "target_position": session.target_position,
                "jd_text": session.jd_text,
                "focus": session.focus,
                "question_count": session.question_count,
                "status": session.status,
                "ability_snapshot": session.ability_snapshot,
                "report": session.report,
                "created_at": session.created_at.isoformat() if session.created_at else None,
                "completed_at": session.completed_at.isoformat() if session.completed_at else None,
                "turns": [
                    {
                        "id": turn.id,
                        "parent_turn_id": turn.parent_turn_id,
                        "kind": turn.kind,
                        "position": turn.position,
                        "question": turn.question,
                        "evidence": turn.evidence,
                        "answer": turn.answer,
                        "evaluation": turn.evaluation,
                        "created_at": turn.created_at.isoformat() if turn.created_at else None,
                        "answered_at": turn.answered_at.isoformat() if turn.answered_at else None,
                    }
                    for turn in db.query(InterviewTurn)
                    .filter(InterviewTurn.session_id == session.id)
                    .order_by(InterviewTurn.id)
                    .all()
                ],
            }
            for session in db.query(InterviewSession)
            .order_by(InterviewSession.id)
            .all()
        ],
        "resume_profile": (
            {
                "name": profile.name,
                "phone": profile.phone,
                "email": profile.email,
                "native": profile.native,
                "birth": profile.birth,
                "target_position": profile.target_position,
                "edu_time": profile.edu_time,
                "edu_school": profile.edu_school,
                "edu_major": profile.edu_major,
                "edu_gpa": profile.edu_gpa,
                "edu_courses": profile.edu_courses,
            }
            if profile
            else None
        ),
    }


@app.delete("/api/all-data", status_code=204)
def delete_all_data(db: Session = Depends(get_db)):
    """清空全部资料（不可恢复）。设置项保留。"""
    db.query(InterviewTurn).delete()
    db.query(InterviewSession).delete()
    db.query(GapAnalysis).delete()
    db.query(Document).delete()
    db.query(Folder).delete()
    db.query(Ability).delete()
    db.query(StudyTask).delete()
    db.query(ResumeProfile).delete()
    db.commit()
    return None


# ---------- 运行状态（开发维护用） ----------
@app.middleware("http")
async def _record_server_errors(request, call_next):
    resp = await call_next(request)
    if resp.status_code >= 500:
        _ERRORS.appendleft(
            {"time": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), "path": request.url.path, "status": resp.status_code}
        )
    return resp


@app.get("/api/system-status")
def system_status(db: Session = Depends(get_db)):
    """模型配置与运行状态（不包含任何密钥内容）。"""
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "model": MODEL,
        "api_key_configured": bool(get_api_key()),
        "api_key_source": key_source(),
        "ai_enabled": _ai_enabled(db),
        "db_ok": db_ok,
        "counts": {
            "folders": db.query(Folder).count(),
            "documents": db.query(Document).count(),
            "abilities": db.query(Ability).count(),
            "study_tasks": db.query(StudyTask).count(),
            "interviews": db.query(InterviewSession).count(),
            "gap_analyses": db.query(GapAnalysis).count(),
        },
        "recent_errors": list(_ERRORS),
    }


@app.post("/api/system-status/test")
def test_model_connection(db: Session = Depends(get_db)):
    """发一个极小的请求验证模型服务连通性。"""
    _require_ai(db)

    if not get_api_key():
        raise HTTPException(status_code=400, detail="请在「设置」页填写自己的 DeepSeek API Key")
    try:
        reply = answer_from_snippets("请只回复：ok", [{"title": "ping", "text": "连接测试"}])
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"ok": True, "reply": reply[:50]}


# ---------- 笔记问答（扩展） ----------
def _chunks(content, size=600):
    """按段落聚合成不超过 size 字符的片段。"""
    out, buf = [], ""
    for para in re.split(r"\n\s*\n", content or ""):
        para = para.strip()
        if not para:
            continue
        if len(buf) + len(para) + 1 > size and buf:
            out.append(buf)
            buf = para
        else:
            buf = f"{buf}\n{para}".strip()
    if buf:
        out.append(buf)
    return out


def _bigrams(s):
    return {s[i : i + 2] for i in range(len(s) - 1) if s[i : i + 2].strip()}


@app.post("/api/ask")
def ask_endpoint(payload: AskRequest, db: Session = Depends(get_db)):
    """在笔记范围内检索片段并回答问题，返回答案与来源。"""
    _require_ai(db)
    question = (payload.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="请输入问题")

    # 只检索笔记分区下的文本文档
    rows = (
        db.query(Document, Folder)
        .join(Folder, Document.folder_id == Folder.id)
        .filter(Folder.kind == "note", Document.doc_type == "text")
        .all()
    )
    qgrams = _bigrams(question)
    scored = []
    for doc, folder in rows:
        for chunk in _chunks(doc.content):
            score = sum(1 for g in qgrams if g in chunk)
            if score:
                scored.append((score, doc.title, folder.name, chunk))
    scored.sort(key=lambda x: -x[0])
    top = scored[: max(1, min(payload.top_k, 8))]

    if not top:
        return {"answer": "笔记中没有检索到与本问题相关的内容。可以先补充相关笔记后再问。", "sources": []}

    snippets = [{"title": t, "text": c} for _, t, _, c in top]
    try:
        answer = answer_from_snippets(question, snippets)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    sources, seen = [], set()
    for _, title, folder_name, chunk in top:
        if title in seen:
            continue
        seen.add(title)
        sources.append({"title": title, "folder": folder_name, "snippet": chunk[:120]})
    return {"answer": answer, "sources": sources}


def _note_quiz_snippets(db: Session, topic: str, limit: int = 8) -> list:
    """按主题选择笔记片段；主题为空时从全部笔记中随机抽取。"""
    rows = (
        db.query(Document, Folder)
        .join(Folder, Document.folder_id == Folder.id)
        .filter(Folder.kind == "note", Document.doc_type == "text")
        .all()
    )
    candidates = []
    for doc, folder in rows:
        for chunk in _chunks(doc.content):
            if len(chunk.strip()) >= 20:
                candidates.append((doc.title, folder.name, chunk))
    if not candidates:
        return []

    if topic:
        qgrams = _bigrams(topic)
        scored = []
        for title, folder_name, chunk in candidates:
            score = (
                sum(1 for gram in qgrams if gram in chunk)
                if qgrams
                else int(topic.lower() in chunk.lower())
            )
            if score:
                scored.append((score, title, folder_name, chunk))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [
            {"title": title, "folder": folder_name, "text": chunk}
            for _, title, folder_name, chunk in scored[:limit]
        ]

    random.SystemRandom().shuffle(candidates)
    return [
        {"title": title, "folder": folder_name, "text": chunk}
        for title, folder_name, chunk in candidates[:limit]
    ]


@app.post("/api/generate-quiz")
def generate_note_quiz(payload: QuizGenerateRequest, db: Session = Depends(get_db)):
    """根据笔记片段生成回忆自测题，题目参考答案由前端在作答后展示。"""
    _require_ai(db)
    topic = (payload.topic or "").strip()
    if len(topic) > 200:
        raise HTTPException(status_code=400, detail="回忆主题过长")
    snippets = _note_quiz_snippets(db, topic)
    if not snippets:
        detail = "没有找到与该主题相关的笔记，请更换关键词" if topic else "笔记分区中还没有可出题的内容"
        raise HTTPException(status_code=400, detail=detail)
    try:
        questions = generate_quiz(snippets, payload.count)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {
        "questions": questions,
        "source_count": len(snippets),
        "topic": topic,
    }


@app.post("/api/grade-quiz-answer")
def grade_note_quiz_answer(payload: QuizGradeRequest, db: Session = Depends(get_db)):
    """批改一道笔记回忆题。"""
    _require_ai(db)
    question = (payload.question or "").strip()
    answer = (payload.answer or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="缺少题目")
    if not answer:
        raise HTTPException(status_code=400, detail="请输入你的回答")
    if len(answer) > 10000:
        raise HTTPException(status_code=400, detail="回答内容过长")
    try:
        result = grade_answer(question, answer, payload.reference or "")
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return result

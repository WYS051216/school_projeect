"""Pydantic 请求 / 响应模型。"""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class FolderCreate(BaseModel):
    name: str
    parent_id: Optional[int] = None
    kind: str = "note"


class FolderUpdate(BaseModel):
    name: str


class FolderOut(BaseModel):
    id: int
    name: str
    parent_id: Optional[int]
    kind: str
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentCreate(BaseModel):
    folder_id: int
    title: str = ""
    content: str = ""
    doc_type: str = "text"
    description: str = ""
    tags: List[str] = []


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    doc_type: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None


class DocumentOut(BaseModel):
    id: int
    folder_id: int
    title: str
    content: str
    doc_type: str
    description: str
    tags: List[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UploadFileItem(BaseModel):
    path: str      # 相对路径，如 "算法/排序/快排.md"
    content: str   # 文件文本内容


class UploadFolderRequest(BaseModel):
    kind: str = "note"
    files: List[UploadFileItem]


# ---------- 能力证据 ----------
class ExtractAbilitiesRequest(BaseModel):
    document_ids: List[int]  # 用户勾选的文档 id 列表


class ExtractFolderRequest(BaseModel):
    folder_id: int  # 抽取该文件夹（含子文件夹）下所有文档


class AbilityCreate(BaseModel):
    kind: str = "skill"
    name: str
    description: str = ""
    source: Optional[str] = None
    confirmed: bool = True


class AbilityUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    kind: Optional[str] = None
    source: Optional[str] = None
    confirmed: Optional[bool] = None


class AbilityBatchDelete(BaseModel):
    ids: List[int]  # 批量删除的能力 id 列表


class AbilityBatchConfirm(BaseModel):
    ids: List[int]  # 批量确认/取消确认的能力 id 列表
    confirmed: bool = True  # True=确认，False=取消确认


class GenerateResumeSkillsRequest(BaseModel):
    ability_ids: List[int]  # 用户勾选的能力 id 列表
    target_position: str  # 目标岗位，如「C++ 后端开发工程师」


class GenerateFullResumeRequest(BaseModel):
    ability_ids: List[int]  # 用户勾选的能力 id 列表
    target_position: str = ""  # 求职意向（供 AI 生成时参考）


class AbilityOut(BaseModel):
    id: int
    kind: str
    name: str
    description: str
    source: Optional[str]
    confirmed: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- 学习任务 ----------
class StudyTaskCreate(BaseModel):
    title: str  # 任务名称
    requirement: Optional[str] = None  # 对应差距项（JD 要求）
    output: Optional[str] = None  # 预期产出
    done: bool = False  # 是否完成
    status: Optional[Literal["todo", "doing", "done"]] = None
    priority: Literal["high", "medium", "low"] = "medium"


class StudyTaskUpdate(BaseModel):
    title: Optional[str] = None
    requirement: Optional[str] = None
    output: Optional[str] = None
    done: Optional[bool] = None
    status: Optional[Literal["todo", "doing", "done"]] = None
    priority: Optional[Literal["high", "medium", "low"]] = None


class StudyTaskOut(BaseModel):
    id: int
    title: str
    requirement: Optional[str]
    output: Optional[str]
    done: bool
    status: str
    priority: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- 简历个人信息 ----------
class ResumeProfileIn(BaseModel):
    name: str = ""
    phone: str = ""
    email: str = ""
    native: str = ""
    birth: str = ""
    target_position: str = ""
    edu_time: str = ""
    edu_school: str = ""
    edu_major: str = ""
    edu_gpa: str = ""
    edu_courses: str = ""
    photo: str = ""


class ResumeProfileOut(BaseModel):
    id: int
    name: str
    phone: str
    email: str
    native: str
    birth: str
    target_position: str
    edu_time: str
    edu_school: str
    edu_major: str
    edu_gpa: str
    edu_courses: str
    photo: str
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------- 差距分析与学习计划 ----------
class GapAnalysisRequest(BaseModel):
    jd_text: str  # 目标岗位描述
    target_position: str = ""  # 岗位名称（可选，仅用于展示）
    force_refresh: bool = False  # 忽略缓存并重新调用模型


class GenerateStudyPlanRequest(BaseModel):
    report: dict  # 差距分析结果（含 weak / missing）
    target_position: str = ""


# ---------- 设置 ----------
class SettingsIn(BaseModel):
    ai_enabled: Optional[bool] = None
    api_key: Optional[str] = None
    clear_api_key: bool = False


class SettingsOut(BaseModel):
    ai_enabled: bool = True
    api_key_configured: bool = False
    api_key_source: str = "none"


# ---------- 笔记问答（扩展） ----------
class AskRequest(BaseModel):
    question: str
    top_k: int = 4


# ---------- 笔记回忆自测 ----------
class QuizGenerateRequest(BaseModel):
    topic: str = ""
    count: Literal[3, 5] = 3


class QuizGradeRequest(BaseModel):
    question: str
    answer: str
    reference: str = ""


# ---------- 面试自测 ----------
class InterviewCreate(BaseModel):
    target_position: str = Field(min_length=1, max_length=100)
    jd_text: str = Field(min_length=1, max_length=30000)
    focus: Literal["project", "fundamentals", "behavioral"] = "fundamentals"
    question_count: Literal[3, 5] = 5


class InterviewAnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=10000)


class InterviewSessionOut(BaseModel):
    id: int
    target_position: str
    jd_text: str
    focus: str
    question_count: int
    status: str
    ability_snapshot: List[dict]
    report: Optional[dict] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class InterviewTurnOut(BaseModel):
    id: int
    session_id: int
    parent_turn_id: Optional[int] = None
    kind: str
    position: int
    question: str
    evidence: List[str] = []
    answer: str
    evaluation: Optional[dict] = None
    created_at: datetime
    answered_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class InterviewDetailOut(BaseModel):
    session: InterviewSessionOut
    turns: List[InterviewTurnOut]

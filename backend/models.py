"""数据表模型定义。

数据结构：文件夹树 + 文档。
    Folder   ：文件夹节点，parent_id 指向父文件夹，支持多层嵌套。   
    Document ：文件夹下的一篇 Markdown / 文本文档。
kind 字段区分大区：note(笔记) / project(项目经历) / achievement(成果)。
"""
from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text

from database import Base


class Folder(Base):
    __tablename__ = "folders"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    parent_id = Column(Integer, ForeignKey("folders.id"), nullable=True)  # null = 顶层文件夹
    kind = Column(String(20), nullable=False, default="note")  # note / project
    created_at = Column(DateTime, default=datetime.utcnow)


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    folder_id = Column(Integer, ForeignKey("folders.id"), nullable=False)
    title = Column(String(200), nullable=False, default="")
    content = Column(Text, nullable=False, default="")  # 文本内容，或图片的 base64
    doc_type = Column(String(10), nullable=False, default="text")  # text / image
    description = Column(Text, nullable=False, default="")  # 图片的文字描述（如奖项名称）
    tags = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Ability(Base):
    """能力证据：大模型从笔记 / 项目经历中抽取出的结构化能力条目。"""

    __tablename__ = "abilities"

    id = Column(Integer, primary_key=True, index=True)
    kind = Column(String(20), nullable=False, default="skill")  # skill / project / achievement
    name = Column(String(200), nullable=False)  # 技能名 / 项目名 / 成果名
    description = Column(Text, nullable=False, default="")  # 详细描述
    source = Column(String(200), nullable=True)  # 来源文档标题（可追溯）
    confirmed = Column(Boolean, nullable=False, default=False)  # 用户是否确认
    created_at = Column(DateTime, default=datetime.utcnow)


class StudyTask(Base):
    """学习任务：差距分析后生成的阶段性学习计划中的单个任务，可长期追踪。"""

    __tablename__ = "study_tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)  # 任务名称
    requirement = Column(Text, nullable=True)  # 对应差距项（JD 要求）
    output = Column(Text, nullable=True)  # 预期产出（学习笔记 / Demo 代码等）
    done = Column(Boolean, nullable=False, default=False)  # 是否完成
    status = Column(String(10), nullable=False, default="todo")  # todo / doing / done
    priority = Column(String(10), nullable=False, default="medium")  # high / medium / low
    created_at = Column(DateTime, default=datetime.utcnow)  # 创建时间


class ResumeProfile(Base):
    """简历个人信息：持久化保存，生成简历时自动填充，避免重复输入。"""

    __tablename__ = "resume_profile"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False, default="")  # 姓名
    phone = Column(String(30), nullable=False, default="")  # 电话
    email = Column(String(100), nullable=False, default="")  # 邮箱
    native = Column(String(100), nullable=False, default="")  # 籍贯
    birth = Column(String(30), nullable=False, default="")  # 出生年月
    target_position = Column(String(100), nullable=False, default="")  # 求职意向
    edu_time = Column(String(50), nullable=False, default="")  # 就读时间
    edu_school = Column(String(100), nullable=False, default="")  # 学校
    edu_major = Column(String(100), nullable=False, default="")  # 专业
    edu_gpa = Column(String(100), nullable=False, default="")  # GPA
    edu_courses = Column(Text, nullable=False, default="")  # 主修课程
    photo = Column(Text, nullable=False, default="")  # 证件照（base64）
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Setting(Base):
    """全局设置（单用户）：键值对，目前用于 AI 调用授权开关。"""

    __tablename__ = "settings"

    key = Column(String(50), primary_key=True)
    value = Column(String(200), nullable=False, default="")


class InterviewSession(Base):
    """一次面试自测：保存配置、出题依据快照和最终复盘。"""

    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    target_position = Column(String(100), nullable=False, default="")
    jd_text = Column(Text, nullable=False)
    focus = Column(String(20), nullable=False, default="fundamentals")
    question_count = Column(Integer, nullable=False, default=5)
    status = Column(String(20), nullable=False, default="active")
    ability_snapshot = Column(JSON, nullable=False, default=list)
    report = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


class InterviewTurn(Base):
    """面试中的一道主问题或追问，以及对应的回答和点评。"""

    __tablename__ = "interview_turns"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=False, index=True)
    parent_turn_id = Column(Integer, ForeignKey("interview_turns.id"), nullable=True)
    kind = Column(String(10), nullable=False, default="main")  # main / followup
    position = Column(Integer, nullable=False, default=1)
    question = Column(Text, nullable=False)
    evidence = Column(JSON, nullable=False, default=list)
    answer = Column(Text, nullable=False, default="")
    evaluation = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    answered_at = Column(DateTime, nullable=True)


class GapAnalysis(Base):
    """已保存的岗位差距分析，按输入指纹复用，避免重复调用模型。"""

    __tablename__ = "gap_analyses"

    id = Column(Integer, primary_key=True, index=True)
    target_position = Column(String(100), nullable=False, default="")
    jd_text = Column(Text, nullable=False)
    fingerprint = Column(String(64), nullable=False, index=True)
    ability_snapshot = Column(JSON, nullable=False, default=list)
    report = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

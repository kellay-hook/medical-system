from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import SessionLocal, init_db
from .models import Department, KnowledgeDocument, User
from .runtime import get_runtime
from .security import hash_password
from .services.rag import index_document


def seed_departments(db: Session) -> dict[str, Department]:
    definitions = [
        ("全科医学科", "general"),
        ("急诊科", "emergency"),
        ("呼吸内科", "respiratory"),
        ("心血管内科", "cardiology"),
        ("消化内科", "gastroenterology"),
        ("神经内科", "neurology"),
        ("皮肤科", "dermatology"),
        ("妇产科", "obgyn"),
        ("儿科", "pediatrics"),
        ("精神心理科", "psychiatry"),
    ]
    result: dict[str, Department] = {}
    for name, code in definitions:
        department = db.execute(select(Department).where(Department.code == code)).scalar_one_or_none()
        if department is None:
            department = Department(name=name, code=code)
            db.add(department)
            db.flush()
        result[code] = department
    return result


def seed_users(db: Session, departments: dict[str, Department]) -> None:
    definitions = [
        ("admin", "Admin@12345", "系统管理员", "admin", None),
        ("doctor", "Doctor@12345", "张医生", "doctor", departments["general"].id),
        ("cardio", "Doctor@12345", "李医生", "doctor", departments["cardiology"].id),
        ("hospital", "Hospital@12345", "医院管理员", "hospital_admin", None),
        ("data", "Data@12345", "数据平台管理员", "data_admin", None),
        ("auditor", "Auditor@12345", "审计员", "auditor", None),
    ]
    for username, password, display_name, role, department_id in definitions:
        existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if existing is not None:
            continue
        db.add(
            User(
                username=username,
                password_hash=hash_password(password),
                display_name=display_name,
                role=role,
                department_id=department_id,
            )
        )


def seed_knowledge(db: Session) -> None:
    knowledge_dir = Path(__file__).parent / "data" / "knowledge"
    if not knowledge_dir.exists():
        return
    runtime = get_runtime()
    for path in sorted(knowledge_dir.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        first_line = next((line.strip("# ").strip() for line in content.splitlines() if line.strip()), path.stem)
        title = first_line[:300]
        document = db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.title == title,
                KnowledgeDocument.version == "0.1-demo",
            )
        ).scalar_one_or_none()
        if document is None:
            document = KnowledgeDocument(
                title=title,
                source="演示知识库（非正式指南，正式交付前必须替换）",
                version="0.1-demo",
                department_id=None,
                published=True,
                content=content,
                file_path=str(path),
            )
            db.add(document)
            db.flush()
        if not document.chunks:
            index_document(db, document, store=runtime.store, embedder=runtime.embedder)
    db.commit()


def seed_all() -> None:
    init_db()
    settings = get_settings()
    if not settings.seed_on_startup:
        return
    with SessionLocal() as db:
        departments = seed_departments(db)
        seed_users(db, departments)
        db.commit()
        seed_knowledge(db)
        from .seed_domain import seed_domain_data

        seed_domain_data(db, departments)


if __name__ == "__main__":
    seed_all()
    print("seed complete")
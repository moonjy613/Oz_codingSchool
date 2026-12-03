# 팀원1 - 김지혜 - users 테이블
import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Gender(str, enum.Enum):
    M = "M"  # male
    F = "F"  # female


class Role(str, enum.Enum):
    PENDING = "PENDING"  # 권한 부여 대기
    STAFF = "STAFF"      # 폐렴 추적 관련 데이터 CRUD 허용
    ADMIN = "ADMIN"      # 전체 데이터 CRUD 허용


class Department(str, enum.Enum):
    MEDICAL = "MEDICAL"    # 의료진
    DEV = "DEV"            # 개발팀
    RESEARCH = "RESEARCH"  # 연구진


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    hashed_password: Mapped[str | None] = mapped_column(String(255), comment="평문 저장 x -> 해쉬화 된 비밀번호 저장")
    name: Mapped[str | None] = mapped_column(String(20))
    phone_number: Mapped[str | None] = mapped_column(String(20), unique=True, comment="유저 휴대폰 번호")
    gender: Mapped[Gender] = mapped_column(Enum(Gender, name="gender"), nullable=False, comment="성별 선택")
    department: Mapped[Department] = mapped_column(Enum(Department, name="department"), nullable=False, comment="부서 선택")
    role: Mapped[Role] = mapped_column(Enum(Role, name="role"), nullable=False, comment="부여된 역할 권한")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1", comment="계정 활성화 여부")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="유저 생성 일시")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=func.now(), comment="유저 정보 수정 일시")


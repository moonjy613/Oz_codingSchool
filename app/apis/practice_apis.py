from fastapi import APIRouter
from pydantic import BaseModel

# ──────────────────────────────
# 라우터 만들기
# 이 파일의 모든 주소 앞에 "/practice_api" 가 자동으로 붙어요.
# ──────────────────────────────
router = APIRouter(prefix="/practice_api", tags=["practice_api"])

# ──────────────────────────────
# 회원 목록 (DB 대신 쓰는 리스트)
# ──────────────────────────────
user_list = [
    {
        "id": 1,
        "name": "홍길동",
        "age": 24,
        "email": "gildong24@example.com",
        "password": "Password1234!!",
    },
    {
        "id": 2,
        "name": "장문복",
        "age": 21,
        "email": "moonluck12@example.com",
        "password": "Check1321!",
    },
    {
        "id": 3,
        "name": "임우진",
        "age": 31,
        "email": "limousine33@example.com",
        "password": "lwsPAssword12@",
    },
]


# ──────────────────────────────
# 응답 모양 (팀원 모두 같이 쓰는 스키마)
# 조회 결과에는 비밀번호를 빼고 id, name, age, email 만 보여줘요.
# ──────────────────────────────
class UserResponse(BaseModel):
    id: int
    name: str
    age: int
    email: str


# ──────────────────────────────
# ① 전체 회원 목록 조회  (담당: 김지혜 / feat/user-list)
# ──────────────────────────────
@router.get("/users", response_model=list[UserResponse], summary="① 전체 회원 목록 조회")
async def get_users():
    return user_list


# ──────────────────────────────
# ↓ 팀원 작업은 이 아래에 이어서 추가해주세요 ↓
#   ② 개별 회원 조회 · ⑤ 삭제  : feat/user-detail-delete
#   ③ 신규 회원 추가            : feat/user-create
#   ④ 회원 정보 수정            : feat/user-update
# ──────────────────────────────

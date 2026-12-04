from fastapi import APIRouter

router = APIRouter(
    prefix="/api/v1/users",
    tags=["Users"]
)

# Day05 회원 CRUD API 구현 예정
# GET    ""           : 전체 회원 조회
# GET    "/{user_id}" : 개별 회원 조회
# POST   ""           : 신규 회원 생성
# PATCH  "/{user_id}" : 회원 정보 수정
# DELETE "/{user_id}" : 회원 삭제

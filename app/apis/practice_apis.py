from fastapi import APIRouter, HTTPException

router = APIRouter(
    prefix="/practice_api",
    tags=["Practice API"]
)

# app/apis/practice_apis.py
user_list = [
	{
		"id": 1,
		"name": "홍길동",
		"age": 24,
		"email": "gildong24@example.com",
		"password": "Password1234!!"
	},
	{
		"id": 2,
		"name": "장문복",
		"age": 21,
		"email": "moonluck12@example.com",
		"password": "Check1321!"
	},
	{
		"id": 3,
		"name": "임우진",
		"age": 31,
		"email": "limousine33@example.com",
		"password": "lwsPAssword12@"
	}
]

# 개별 회원 조회 API
@router.get("/users/{user_id}", summary="개별 회원 조회 API")
def get_user_handler(user_id: int):
    for user in user_list:
        if user["id"] == user_id:
            return {
                "id": user["id"],
                "name": user["name"],
                "age": user["age"],
                "email": user["email"]
            }

    raise HTTPException(
        status_code=404,
        detail="회원을 찾을 수 없습니다."
    )


# 개별 회원 삭제 API
@router.delete("/users/{user_id}", summary="개별 회원 삭제 API")
def delete_user_handler(user_id: int):

    for user in user_list:
        if user["id"] == user_id:
            user_list.remove(user)

            return {
                "message": "회원이 삭제되었습니다."
            }

    raise HTTPException(
        status_code=404,
        detail="회원을 찾을 수 없습니다."
    )
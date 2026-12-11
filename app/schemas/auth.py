# ----- Stage 5 로그인 ① (담당: 문지윤) -----
from pydantic import BaseModel


# POST /users/login 응답 Schema
# refresh token은 응답 본문이 아니라 HttpOnly 쿠키로 보낸다.
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.staticfiles import StaticFiles
from starlette.responses import FileResponse


from app.apis.practice_apis import router as practice_router
from app.apis.auth import router as auth_router
from app.apis.admin import router as admin_router
from app.apis.users import router as users_router
from app.apis.patients import router as patients_router
from app.apis.medical_records import router as medical_records_router
from app.core.exception_handlers import (
    InternalServerErrorMiddleware,
    handle_request_validation_error,
)


from worker import model


@asynccontextmanager
async def lifespan(app: FastAPI):
    model.load_model()
    yield


app = FastAPI(lifespan=lifespan)
app.add_exception_handler(RequestValidationError, handle_request_validation_error)
app.add_middleware(InternalServerErrorMiddleware)

# 연습용 API 라우터 연결 (아래 catch_all 보다 먼저 등록해야 동작해요)
app.include_router(practice_router)

# Stage 5 로그인: /users/login, /users/me
# users 라우터의 /users/{user_id}보다 먼저 등록해야 /users/me가 422로 잘못 처리되지 않아요
app.include_router(auth_router)

# Stage 5 ④ 관리자: /admin/users, /admin/users/role (catch_all보다 먼저 등록)
app.include_router(admin_router)

# Day05 신규 DB 기반 회원 API
app.include_router(users_router)
app.include_router(patients_router)
app.include_router(medical_records_router)

BASE_DIR = Path(__file__).resolve().parent.parent

# 만약 static, media 폴더가 존재하지 않으면 생성
if not (BASE_DIR / "static").exists():
    os.mkdir(BASE_DIR / "static")
if not (BASE_DIR / "media").exists():
    os.mkdir(BASE_DIR / "media")

# 'static' 폴더를 '/static' 경로로 마운트 (CSS, JS 파일 서빙용)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
# 'media' 폴더를 '/media' 경로로 마운트 (사용자 업로드 파일 서빙용)
app.mount("/media", StaticFiles(directory=BASE_DIR / "media"), name="media")


@app.get(path="/healthcheck", status_code=200, include_in_schema=False)
async def healthcheck():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/{path:path}", include_in_schema=False)
async def catch_all(path: str):
    # API나 정적 파일 경로는 제외 (FastAPI가 먼저 매칭하지 못한 경우에만 실행됨)
    if (
        path.startswith("api/v1")
        or path.startswith("static/")
        or path.startswith("media/")
    ):
        from fastapi import HTTPException

        raise HTTPException(status_code=404)
    return FileResponse(BASE_DIR / "static" / "index.html")

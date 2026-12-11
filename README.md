# AI Health Web Assignment

## 개발 환경 준비

저장소 루트에서 실행합니다. Python 3.13 이상, uv, Docker Desktop 또는 Docker Engine과 Docker Compose가 필요합니다. `.env.example`의 키를 참고해 로컬 `.env`에 DB 접속 설정을 준비합니다.

```bash
uv sync --locked
docker compose up -d mysql
docker compose ps mysql
```

`mysql` 서비스가 실행 중이고 상태가 `healthy`인지 확인합니다.

> **JWT 비밀키**: 로그인 토큰 서명에 쓰는 `JWT_SECRET_KEY`는 `.env`에 없으면 `app/core/config.py`의 **개발용 기본값**을 씁니다. 로컬 개발·테스트에서는 그대로 써도 되지만, **배포할 때는 반드시 `.env`에 추측하기 어려운 긴 값으로 바꿉니다.** 예: `python -c "import secrets; print(secrets.token_urlsafe(48))"`로 만든 값을 `JWT_SECRET_KEY=`에 넣습니다.

## Alembic Migration Guide

이 프로젝트는 데이터베이스 마이그레이션을 위해 Alembic을 사용합니다.

### 적용 상태 확인

```bash
uv run --no-sync alembic current
uv run --no-sync alembic heads
uv run --no-sync alembic check
```

### 1. 마이그레이션 파일 생성 (자동 생성)
모델(`app/models/`)이 변경된 경우 다음 명령어를 실행하여 마이그레이션 파일을 생성합니다.
```bash
uv run alembic revision --autogenerate -m "변경 내용 설명"
```

### 2. 데이터베이스에 반영
`upgrade head`는 DB 스키마를 변경할 수 있습니다. 신규 DB를 준비하거나, 기존 DB의 접속 대상과 현재 리비전을 확인해 적용이 필요한 경우에 실행합니다.
```bash
uv run alembic upgrade head
```

### 3. 이전 상태로 되돌리기 (Rollback)
마지막 마이그레이션을 취소하려면 다음 명령어를 실행합니다.
```bash
uv run alembic downgrade -1
```

## FastAPI 실행

```bash
uv run --no-sync fastapi dev app/main.py
```

기본 주소는 `http://127.0.0.1:8000`입니다. [Swagger UI](http://127.0.0.1:8000/docs)에서 API를 확인할 수 있습니다. 서버를 종료하려면 실행한 터미널에서 `Ctrl+C`를 누릅니다.

## 첫 관리자 만들기

회원가입한 회원은 항상 승인 대기(`PENDING`) 권한입니다. 관리자(`ADMIN`)를 만드는 API는 없으므로, 첫 관리자는 가입한 회원의 권한을 MySQL에서 직접 바꿉니다. 그 뒤로는 관리자가 화면의 "회원 관리"(`PATCH /api/v1/admin/users/role`)에서 다른 회원의 권한을 바꿉니다.

```bash
docker compose exec mysql sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE"'
```

```sql
UPDATE users SET role = 'ADMIN' WHERE email = '관리자로 쓸 이메일';
```

바꾼 회원의 브라우저를 새로고침하면 상단에 "회원 관리" 메뉴가 보입니다. 관리자는 본인의 권한을 바꿀 수 없습니다.

### 로컬에서 화면을 처음 쓰는 순서

화면은 로그인해야 쓸 수 있습니다(임시 로그인 없음).

1. 브라우저에서 회원가입하고 로그인합니다. 처음에는 승인 대기(`PENDING`)라 환자 화면이 막힙니다.
2. 위 SQL로 본인 계정을 `ADMIN`으로 바꾸고 새로고침합니다.
3. 다른 회원은 "회원 관리"에서 `STAFF`(일반회원)로 승인합니다.

권한별로 쓸 수 있는 기능은 다음과 같습니다.

| 권한 | 환자 등록·진료기록 등록 | 환자 조회·수정·삭제, 진료기록 조회, AI 예측 | 회원 관리 |
|---|---|---|---|
| `PENDING` | 불가 | 불가 | 불가 |
| `STAFF`, 부서 `MEDICAL` | 가능 | 가능 | 불가 |
| `STAFF`, 부서 `DEV`·`RESEARCH` | 불가 | 가능 | 불가 |
| `ADMIN` | 가능 | 가능 | 가능 |

`STAFF`가 마이페이지에서 부서를 바꾸면 `PENDING`으로 돌아가 관리자의 재승인이 필요합니다.

## 자동화 테스트

```bash
uv run --no-sync python -B -m unittest discover -s tests -v
```

현재 테스트는 모의 DB 세션과 FastAPI 의존성 오버라이드를 사용하므로 MySQL을 기동하지 않아도 됩니다. `-B`는 바이트코드 파일 생성을 막습니다. 앱을 가져올 때 `static` 또는 `media` 디렉터리가 없으면 앱이 해당 디렉터리를 생성합니다.

## 개발 환경 종료

```bash
docker compose stop mysql
```

이 명령은 MySQL 컨테이너를 중지하고 데이터 볼륨을 보존합니다.

`docker compose down -v`는 DB 볼륨을 삭제하므로 사용하지 않습니다.

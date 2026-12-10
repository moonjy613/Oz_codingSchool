# 회원 삭제 API 명세서 (user_delete)

> 본 문서는 Day05 개별 API 구현 및 검증 기록입니다. 최신 계약은 [Day05 회원 관리 API 통합 명세서](../5일차_USER_API_설계.md)를 참고해 주세요.

> **2026-12-10 변경 (Stage 5 ②-0, 팀장 MJY)**: 삭제 방식을 Soft Delete에서 **실제 삭제**로 바꿨다. 근거와 상세는 [Stage 5 설계 ②](../stage5_auth/02_내정보_탈퇴_설계.md) §3.
> - Repository `deactivate_user` → `delete_user`(`db.delete`). Service·API의 함수 이름과 응답(204·404·422·500)은 같다.
> - 마이그레이션 `7c3e1a9d5b20`: `xray_images.uploader_id`를 NULL 허용 + `ON DELETE SET NULL`. X-Ray를 올린 회원도 삭제되고, 그 X-Ray의 업로더 칸만 비워진다.
> - 삭제된 회원의 이메일·전화번호로 다시 가입할 수 있다. 예전에 Soft Delete된 회원은 계속 404.
> - 아래 본문(§7 4번, §8 삭제 방식·X-ray 업로더 회원 행 등)은 Day05 당시 기록이다.

> **2026-12-10 변경 (Stage 5 ④, 팀장 MJY)**: 이 API는 **관리자 전용**이 됐다. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 관리자가 아니면 403 `권한이 없습니다.`. 라우트에 `dependencies=[Depends(require_admin)]`만 추가했고 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ④](../stage5_auth/04_관리자_설계.md) §5-3.

- 담당: 지혜
- 브랜치: `d5-user-delete`
- 근거: `D5_common_api_contract.md`(팀 공통 기준), REQ-USER-009, 팀장 PR #20 리뷰(Soft Delete 변경 요청), `docs/team_guide/D5_api_development_guide.md` 2·3절, Day04 ORM(`app/models/users.py`, `app/models/xray_images.py`), migration `2e8404b01b74`

## 1. 목적

`user_id`로 지정한 회원 1명을 탈퇴 처리한다. DB 행은 지우지 않고 `is_active`를 `False`로 바꾼다 (Soft Delete).

## 2. Method / Endpoint

| 항목 | 내용 |
| --- | --- |
| Method | `DELETE` |
| Endpoint | `/api/v1/users/{user_id}` |
| Router | `app/apis/users.py`의 기존 `router` (prefix `/api/v1/users`, tags `Users`) |
| 인증 | N/A (Day05 범위는 로그인·JWT 없음) |

## 3. Path / Query Parameters

| 이름 | 위치 | 타입 | 필수 | 검증 |
| --- | --- | --- | --- | --- |
| `user_id` | Path | int | Y | 정수가 아니면 422 (FastAPI 자동 검증) |

Query Parameters: N/A

## 4. Request Body

N/A (본문 없음)

## 5. 성공 응답

| Status | 본문 |
| --- | --- |
| `204 No Content` | 없음 |

## 6. 오류 응답

| Status | 조건 | 응답 예시 |
| --- | --- | --- |
| `404 Not Found` | 해당 `user_id`의 회원이 없음, 또는 이미 비활성화(`is_active=False`)된 회원 | `{"detail": "회원을 찾을 수 없습니다."}` |
| `422 Unprocessable Entity` | `user_id`가 정수가 아님 (예: `/api/v1/users/abc`) | FastAPI 기본 검증 오류 |
| `500 Internal Server Error` | 예상하지 못한 서버·DB 오류 | FastAPI 기본 오류 |

## 7. 비즈니스 로직

1. Router가 `db: AsyncSession = Depends(async_get_db)`로 세션을 받아 Service에 넘긴다.
2. Service가 Repository의 `get_user_by_id(db, user_id)`로 회원을 찾는다.
3. 회원이 없거나 이미 `is_active=False`이면 `UserNotFoundError` → Router에서 404로 바꾼다.
4. 활성 회원이면 Repository의 `deactivate_user(db, user)`가 `is_active=False`로 바꾸고 `flush`한다. (DB 행은 삭제하지 않음)
5. Service가 `await db.commit()`으로 확정한다.
6. DB 오류(`SQLAlchemyError`)가 나면 `await db.rollback()` 후 오류를 그대로 올린다 (500).
7. 성공하면 Router가 본문 없이 204를 돌려준다.

### 계층별 함수 (공통 가이드 3절 계약)

| 계층 | 파일 | 함수 |
| --- | --- | --- |
| Repository | `app/repositories/users.py` | `deactivate_user(db, user) -> None` (지혜), `get_user_by_id(db, user_id) -> User \| None` (신애 담당 재사용) |
| Service | `app/services/users.py` | `delete_user(db, user_id) -> None` |
| API | `app/apis/users.py` | `delete_user(user_id, db)` → `DELETE "/{user_id}"`, `status_code=204` |
| Schema | `app/schemas/users.py` | N/A (요청·응답 본문 없음) |
| 예외 | `app/core/exceptions.py` (팀장) | `UserNotFoundError` |

## 8. 정책 및 의존성

| 항목 | 내용 | 근거 |
| --- | --- | --- |
| 삭제 방식 | **Soft Delete**: 기존 `is_active` 필드를 `False`로 변경, DB 행 유지 | 팀장 리뷰. 의료 데이터 보존, 참조 무결성 유지, 이력 추적 |
| REQ-USER-009와의 차이 | 요구사항은 "DB에서 즉시 삭제"이나 팀 정책으로 Soft Delete 채택 | 팀 공통 기준에 반영 예정 (팀장) |
| X-ray 업로더 회원 | 정상 처리(204). 회원 행과 `xray_images.uploader_id` 관계 그대로 유지 | 행을 지우지 않으므로 FK 충돌 없음 → 409 제거 |
| 이미 비활성화된 회원 | 404 | 팀장 리뷰 |
| ORM / Migration | 변경 없음 (`deleted_at` 추가 안 함) | 팀장 리뷰, 공통 기준 |
| 오류 처리 | Service에서 공통 예외 발생 → API에서 HTTPException 변환 | 공통 기준 9절 |
| 의존: `get_user_by_id` | 신애 담당. 통합 전에는 로컬 임시 구현으로 테스트, 통합 후 제거 | 공통 기준 7·10절 |
| 의존: `app/core/exceptions.py` | 팀장 담당. 통합 전에는 로컬 임시 파일로 테스트, 커밋하지 않음 | 공통 기준 9·10절 |

## 9. 테스트 사례

| # | 시나리오 | 기대 결과 |
| --- | --- | --- |
| 1 | 활성 회원 삭제 | 204, 본문 없음 |
| 2 | 1번 직후 같은 회원 GET 상세 조회 | 신애님 GET 정책에 따름 (통합 후 확인) |
| 3 | MySQL `SELECT id, is_active FROM users WHERE id=삭제한id` | 행 유지, `is_active = 0` |
| 4 | 같은 회원 다시 DELETE (이미 비활성화) | 404 |
| 5 | 없는 ID(예: 999999) DELETE | 404 |
| 6 | `/api/v1/users/abc` DELETE | 422 |
| 7 | 다른 회원 상태 확인 (MySQL) | 삭제하지 않은 회원은 `is_active = 1` 그대로 |
| 8 | X-ray를 올린 회원 DELETE | 204, 회원 행 유지 + `is_active = 0`, X-ray의 `uploader_id` 관계 유지 |
| 9 | 다른 활성 회원 정상 DELETE | 204 |

테스트 데이터는 가상 회원만 사용한다.

## 10. 테스트 결과

| # | 결과 | 비고 |
| --- | --- | --- |
| 1 | 통과 (204) | Swagger, id=3 |
| 3 | 통과 | MySQL: id=3 행 유지, `is_active = 0` |
| 4 | 통과 (404) | 같은 id=3 재삭제, "회원을 찾을 수 없습니다." |
| 5 | 통과 (404) | id=999999 |
| 7 | 통과 | id=3 삭제 직후 id=4는 `is_active = 1` 그대로 |
| 9 | 통과 (204) | id=4 삭제 후 MySQL `is_active = 0` |
| 2 | 미검증 | GET 상세(신애) 통합 전 |
| 6 | 미검증 | 문자 id는 FastAPI가 422 처리 (Swagger 입력칸이 숫자만 받음) |
| 8 | 미검증 | X-ray 등록 API 없음 |

## 11. 최종 정책 검증

Soft Delete는 회원 행을 유지하고 `is_active=False`로 변경한다. 탈퇴 회원은 GET 목록에서 제외되며 상세 GET, PATCH 및 재삭제는 404와 `회원을 찾을 수 없습니다.`를 반환한다. 탈퇴 회원의 이메일 또는 휴대폰 번호는 재가입에 사용할 수 없다.

최종 MySQL 검증에서 신규 테스트 회원의 DELETE 204 및 빈 본문, 행 유지·비활성화·`updated_at` 갱신, 미존재 및 재삭제 404, GET 목록 제외와 상세 404를 확인했다. 기존 표는 담당자의 당시 결과다.

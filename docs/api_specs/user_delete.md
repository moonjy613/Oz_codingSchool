# 회원 삭제 API 명세서 (user_delete)

- 담당: 지혜
- 브랜치: `d5-user-delete`
- 근거: `D5_common_api_contract.md`(팀 공통 기준), REQ-USER-009 (회원 탈퇴 시 DB에서 회원 정보 즉시 삭제), `docs/team_guide/D5_api_development_guide.md` 2·3절, Day04 ORM(`app/models/users.py`, `app/models/xray_images.py`), migration `2e8404b01b74`

## 1. 목적

`user_id`로 지정한 회원 1명을 삭제한다.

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
| `404 Not Found` | 해당 `user_id`의 회원이 없음 (이미 삭제된 경우 포함) | `{"detail": "회원을 찾을 수 없습니다."}` |
| `409 Conflict` | 이 회원이 올린 X-ray 이미지가 있어 삭제할 수 없음 (`xray_images.uploader_id` FK) | `{"detail": "연관된 X-ray 이미지가 있어 회원을 삭제할 수 없습니다."}` |
| `422 Unprocessable Entity` | `user_id`가 정수가 아님 (예: `/api/v1/users/abc`) | FastAPI 기본 검증 오류 |

## 7. 비즈니스 로직

1. Router가 `db: AsyncSession = Depends(async_get_db)`로 세션을 받아 Service에 넘긴다.
2. Service가 Repository의 `get_user_by_id(db, user_id)`로 회원을 찾는다.
3. 없으면 `UserNotFoundError` → Router에서 404로 바꾼다.
4. 있으면 Repository의 `delete_user(db, user)`로 삭제를 세션에 반영한다.
5. Service가 `await db.commit()`으로 확정한다.
6. 삭제 중 `IntegrityError`가 나면 `await db.rollback()` 후 원인을 구분한다. MySQL FK 참조 오류(1451)만 `UserDeletionConflictError` → 409, 그 밖의 오류는 그대로 올려 500.
7. 성공하면 Router가 본문 없이 204를 돌려준다.

### 계층별 함수 (공통 가이드 3절 계약)

| 계층 | 파일 | 함수 |
| --- | --- | --- |
| Repository | `app/repositories/users.py` | `delete_user(db, user) -> None` (지혜), `get_user_by_id(db, user_id) -> User \| None` (신애 담당 재사용) |
| Service | `app/services/users.py` | `delete_user(db, user_id) -> None` |
| API | `app/apis/users.py` | `delete_user(user_id, db)` → `DELETE "/{user_id}"`, `status_code=204` |
| Schema | `app/schemas/users.py` | N/A (요청·응답 본문 없음) |
| 예외 | `app/core/exceptions.py` (팀장) | `UserNotFoundError`, `UserDeletionConflictError` |

## 8. 정책 및 의존성

| 항목 | 내용 | 근거 |
| --- | --- | --- |
| 삭제 방식 | **Hard Delete** (DB 행 삭제), refresh 하지 않음 | REQ-USER-009 "DB에서 즉시 삭제", 공통 기준 8절. **팀장 최종 확인 필요** |
| X-ray 업로더 회원 삭제 | **409로 거부**, 임의 cascade 삭제 안 함 | `xray_images.uploader_id` FK에 `ondelete` 없음 → MySQL이 삭제 거부. 공통 기준 9절 |
| 오류 처리 | Service에서 공통 예외 발생 → API에서 HTTPException 변환 | 공통 기준 9절 |
| 의존: `get_user_by_id` | 신애 담당. 통합 전에는 로컬 임시 구현으로 테스트, 최종 PR에서는 제외 | 공통 기준 7·10절 |
| 의존: `app/core/exceptions.py` | 팀장 담당. 통합 전에는 로컬 임시 파일로 테스트, 커밋하지 않음 | 공통 기준 9·10절 |

## 9. 테스트 사례

| # | 시나리오 | 기대 결과 |
| --- | --- | --- |
| 1 | 존재하는 회원 삭제 | 204, 본문 없음 |
| 2 | 1번 직후 같은 회원 GET 상세 조회 | 404 (신애님 GET 통합 후 확인) |
| 3 | MySQL에서 `SELECT * FROM users WHERE id=삭제한id` | 행 없음 |
| 4 | 같은 회원 다시 DELETE (반복 삭제) | 404 |
| 5 | 없는 ID(예: 999999) DELETE | 404 |
| 6 | `/api/v1/users/abc` DELETE | 422 |
| 7 | 다른 회원 목록 조회 | 삭제한 회원 외에는 그대로 남아 있음 |
| 8 | X-ray를 올린 회원 DELETE | 409, 회원과 X-ray 모두 그대로 남아 있음 |
| 9 | 8번 실패 직후 다른 회원 정상 DELETE | 204 (롤백이 잘 되어 다음 요청에 영향 없음) |

테스트 데이터는 가상 회원만 사용한다.

## 10. 테스트 결과

| # | 결과 | 비고 |
| --- | --- | --- |
| 1 | 통과 (204) | Swagger, id=1 |
| 3 | 통과 | MySQL SELECT 결과 행 없음 |
| 4 | 통과 (404) | 같은 id=1 재삭제 |
| 5 | 통과 (404) | id=999999 |
| 9 | 통과 (204) | id=2 정상 삭제 |
| 2 | 미검증 | GET 상세(신애) 통합 전 |
| 6 | 미검증 | 문자 id는 FastAPI가 422 처리 (Swagger 입력칸이 숫자만 받음) |
| 7 | 미검증 | GET 목록(신애) 통합 전 |
| 8 | 미검증 | X-ray 등록 API 없음 (로컬 복제 환경에서는 409 확인) |
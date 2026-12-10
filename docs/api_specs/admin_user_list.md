# 관리자 회원 목록 조회 API 명세

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-USER-004 관리자 회원 목록, 검색·부서 필터 |
| 담당 | 문지윤 (`MJY`, moonjy613) |
| 브랜치 | `stage5-auth` |
| 구현 파일 | `app/apis/admin.py`, `app/services/admin.py`, `app/core/auth.py`(`require_admin`), `app/repositories/users.py`(`get_users`) |
| 설계 근거 | [Stage 5 설계 ④](../stage5_auth/04_관리자_설계.md) §3 결정 1~4, §5-1 |

## 1. 요약

| 메서드 | 경로 | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| GET | `/api/v1/admin/users` | 200 | 401, 403, 422, 500 |

관리자(`ADMIN`)가 활성 회원 전체를 조회한다. 이름·이메일 검색과 부서 필터를 지원한다. 프론트 `apis.adminGetUsers`가 호출한다.

## 2. 요청

`Authorization: Bearer <access token>` 헤더가 필요하다. 본문은 없다.

| 쿼리 | 형식 | 필수 | 설명 |
| --- | --- | --- | --- |
| `query` | 문자열, 1자 이상 | 아니요 | 이름 또는 이메일 부분 일치 (대소문자 구분 없음) |
| `department` | `MEDICAL` / `DEV` / `RESEARCH` | 아니요 | 부서 정확 일치 |

두 조건을 함께 주면 AND로 결합한다. 검색어 이름은 프론트에 맞춘 `query`이며, 기존 `GET /api/v1/users`의 `keyword`와 다르다.

## 3. 처리 순서

1. 토큰을 확인한다(없음·만료·위조·회원 없음 → 401).
2. 로그인한 회원의 권한이 `ADMIN`이 아니면 403. 권한은 토큰이 아니라 요청마다 DB에서 읽는다.
3. 활성 회원(`is_active=true`)을 권한과 관계없이(PENDING 포함) 조회하고 검색·필터를 적용한다.
4. `id` 오름차순으로 반환한다. 결과가 없으면 `[]`.

## 4. 정상 응답

`200 OK`, 회원 공통 응답(`UserResponse`)의 배열. 비밀번호와 해시는 포함하지 않는다. 아래 값은 형식 예시다.

```json
[
  {
    "id": 8, "email": "moonjytest@example.com", "name": "문지윤테스트",
    "phone_number": "010-0000-0008", "gender": "F", "department": "MEDICAL",
    "role": "ADMIN", "is_active": true,
    "created_at": "2026-12-09T05:00:00", "updated_at": "2026-12-10T12:30:00"
  }
]
```

## 5. 오류 응답

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 401 | 토큰 없음·만료·위조, 회원 없음·비활성 | `{"detail": "인증 정보가 유효하지 않습니다."}`, `WWW-Authenticate: Bearer` |
| 403 | 로그인했지만 `ADMIN`이 아님 (STAFF, PENDING) | `{"detail": "권한이 없습니다."}` (`WWW-Authenticate` 없음) |
| 422 | 잘못된 부서 값(예: `medical team`), 빈 `query` | 공통 422 |
| 500 | 서버·DB 오류 | 공통 500 |

401과 403을 구분한다. 프론트는 401이면 refresh 후 실패 시 로그아웃하고, 403이면 오류 알림만 띄운다.

## 6. 테스트

| 구분 | 파일·방법 | 내용 |
| --- | --- | --- |
| 자동 | `tests/test_admin.py` | 토큰 없음 401, STAFF·PENDING 403(서비스 미호출), ADMIN 통과, DB 권한 즉시 반영, `query`·`department` 전달, 필터 없음, 옛 부서 값·빈 `query` 422, 활성 조건·부서 조건·`ORDER BY users.id` |
| 수동 (2026-12-10) | Swagger, 브라우저 (`USE_TEMP_USER=false`) | id 8 ADMIN: 200, id 오름차순, PENDING 포함, 검색·필터 동작. 브라우저 "회원 관리" 메뉴·목록·검색·부서 필터(대문자 값 전송), STAFF는 메뉴 없음·주소 직접 입력 시 차단 |

## 7. 알려진 한계

- 예전에 Soft Delete된(비활성) 회원은 목록에 나오지 않는다(설계 ④ 결정 2). 화면의 상태 열은 항상 "활성"이다.
- 페이지네이션은 없다.

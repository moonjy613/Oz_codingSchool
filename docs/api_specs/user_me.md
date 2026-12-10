# 내 정보 조회 API 명세

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-USER-006 마이페이지 조회 (① 최소 범위: 조회만) |
| 담당 | 문지윤 (`MJY`, moonjy613) |
| 브랜치 | `stage5-auth` |
| 구현 파일 | `app/apis/auth.py`(`read_me`), `app/core/auth.py`(`get_current_user`) |
| 설계 근거 | [Stage 5 로그인 설계 ①](../stage5_auth/01_로그인_토큰_설계.md) |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| GET | `/api/v1/users/me` | 200 | 401, 500 |

로그인한 회원 본인의 정보를 반환한다. 프론트는 로그인 직후와 새로고침 때(`static/app.js`의 `checkAuth`) 이 API로 현재 사용자(`state.user`)를 채운다. 수정·비밀번호 변경·탈퇴는 ②에서 추가했다: [`user_me_update.md`](user_me_update.md), [`user_me_password.md`](user_me_password.md), [`user_me_delete.md`](user_me_delete.md).

## 2. 요청

```http
GET /api/v1/users/me
Authorization: Bearer <access token>
```

Path·Query·본문 없음. Swagger에서는 오른쪽 위 **Authorize**(이메일·비밀번호 입력, `client_id`·`client_secret`은 비움)로 로그인하면 헤더가 자동으로 붙는다.

## 3. 처리 순서 (`get_current_user` 의존성)

1. `Authorization: Bearer` 헤더가 없으면 401.
2. 토큰 서명 오류·만료·필수 항목 누락이면 401.
3. Refresh Token(`type` `"refresh"`)을 넣으면 401.
4. 토큰의 회원이 없거나 탈퇴(`is_active=false`)면 401.
5. 회원을 `UserResponse`로 반환한다. 권한(`role`) 검사는 하지 않는다(PENDING도 200).

1~3은 DB를 조회하지 않는다. 이 의존성은 이후 로그인이 필요한 API에 `Depends(get_current_user)`로 재사용한다. 권한 부족은 ⑤에서 별도 의존성(403)으로 처리한다.

라우터 순서: `app/main.py`에서 auth 라우터를 users 라우터보다 먼저 등록한다. 그렇지 않으면 `/users/me`가 `/users/{user_id}`에 먼저 걸려 `"me"` 정수 변환 실패(422)가 난다.

## 4. 정상 응답

`200 OK`, 기존 회원 응답과 같은 `UserResponse` (비밀번호·해시 없음)

```json
{
  "id": 8,
  "email": "moonjytest@example.com",
  "name": "문지윤테스트",
  "phone_number": "010-9999-0001",
  "gender": "F",
  "department": "MEDICAL",
  "role": "PENDING",
  "is_active": true,
  "created_at": "2026-12-09T13:25:31",
  "updated_at": null
}
```

`role`은 서버 값 그대로 대문자(`PENDING`/`STAFF`/`ADMIN`)다. 프론트 비교도 대문자로 바꿨다(커밋 `83a3eba`).

## 5. 오류 응답

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 401 | 토큰 없음, 잘못된·만료된 토큰, Refresh Token 사용, 회원 없음·탈퇴 | `{"detail": "인증 정보가 유효하지 않습니다."}` + `WWW-Authenticate: Bearer` |
| 500 | 서버 오류 | 공통 500 |

401 이유를 구분하지 않는다. 프론트는 401을 받으면 refresh(③)를 시도하므로, 권한 부족에는 401을 쓰지 않는다.

## 6. 테스트

| 구분 | 파일·방법 | 내용 |
| --- | --- | --- |
| 자동 | `tests/test_auth_login.py` (의존성 4) | 정상, PENDING 반환, 잘못된 토큰 5가지는 DB 조회 없이 401, 회원 없음·탈퇴 401 |
| 자동 | `tests/test_auth_api.py` (3) | `/me` 200·비밀번호 없음, 토큰 없음·refresh·잘못된 토큰 401, 기존 `/users/{id}` 200(라우터 순서) |
| 수동 (2026-12-09) | Swagger | Authorize 후 200, id 8, `role` `PENDING`, Curl에 `Authorization: Bearer` 포함 |
| 수동 (2026-12-09) | 브라우저 (`USE_TEMP_USER=false`) | PENDING 로그인 → 상단 `문지윤테스트(MEDICAL)`, 홈 "관리자의 승인을 기다리는 중입니다." / DB에서 STAFF로 변경 후 새로고침 → "환자 목록 보기", 환자 목록 열림 |

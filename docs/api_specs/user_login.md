# 로그인 API 명세

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-USER-002 로그인, NFR-USER-001 JWT 인증·인가 (Access·Refresh 발급) |
| 담당 | 문지윤 (`MJY`, moonjy613) |
| 브랜치 | `stage5-auth` |
| 구현 파일 | `app/apis/auth.py`, `app/services/auth.py`, `app/core/security.py`, `app/schemas/auth.py` |
| 설계 근거 | [Stage 5 로그인 설계 ①](../stage5_auth/01_로그인_토큰_설계.md) |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| POST | `/api/v1/users/login` | 200 | 401, 422, 500 |

가입한 이메일과 비밀번호로 로그인한다. 성공하면 Access Token(30분)을 응답 본문으로, Refresh Token(7일)을 HttpOnly 쿠키로 발급한다. 주소와 요청 형식은 템플릿 프론트(`static/apis.js`의 `login`)와 Swagger의 Authorize 버튼이 보내는 형식에 맞췄다.

## 2. 요청

본문 형식: `application/x-www-form-urlencoded` 또는 `multipart/form-data` (JSON 아님)

| 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `username` | string | 필수 | **가입 이메일**. 이름은 OAuth2 표준을 따라 `username`이다 |
| `password` | string | 필수 | 비밀번호 |
| `grant_type`, `scope`, `client_id`, `client_secret` | string | 선택 | OAuth2 표준 칸. 서버는 사용하지 않는다(Swagger 화면에 보임) |

```sh
curl -i -X POST http://127.0.0.1:8000/api/v1/users/login \
  -F username=user@example.com -F password=Test-1234
```

## 3. 처리 순서

1. `username`·`password`가 없으면 FastAPI가 `422`를 반환한다.
2. 이메일로 회원을 조회한다(탈퇴 회원도 조회됨).
3. 회원이 없거나 비밀번호 해시가 없으면, 더미 해시로 비밀번호 확인을 한 번 실행한 뒤 실패 처리한다(응답 시간으로 가입 여부를 추측하지 못하게).
4. 비밀번호가 틀리면 실패.
5. 탈퇴(`is_active=false`) 회원이면 실패. 비밀번호를 먼저 확인한 뒤 거절해 응답 시간을 맞춘다.
6. 3~5의 실패는 모두 같은 `401`이다. 이유를 구분하지 않는다.
7. `PENDING`(승인 대기) 회원도 로그인은 허용한다. 화면 접근 제한은 프론트가 한다(홈의 "승인 대기" 안내).
8. Refresh Token을 쿠키로 설정하고 Access Token을 본문으로 반환한다.

## 4. 정상 응답

`200 OK`

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

응답 헤더:

```
set-cookie: refresh_token=eyJ...; HttpOnly; Max-Age=604800; Path=/api/v1/users; SameSite=lax
```

### 토큰 내용

| | Access | Refresh |
| --- | --- | --- |
| 전달 | 응답 본문 → 이후 요청의 `Authorization: Bearer <토큰>` | HttpOnly 쿠키 `refresh_token` |
| 만료 | 30분 | 7일 |
| payload | `{"sub": "8", "exp": ..., "type": "access"}` | `{"sub": "8", "exp": ..., "type": "refresh"}` |

- 서명 HS256, 비밀키 `JWT_SECRET_KEY`(`.env`, 없으면 개발용 기본값).
- `sub`은 회원 ID(문자열)다. 이메일·이름·권한 등 다른 정보는 넣지 않는다.
- 쿠키 `Secure` 속성은 `REFRESH_COOKIE_SECURE`(기본 `false`, 로컬 http용)로 정한다. 배포(https)에서는 `true`.
- 쿠키 `Path=/api/v1/users`: 브라우저는 `/api/v1/users/...` 요청(refresh, logout)에만 쿠키를 보낸다.

## 5. 오류 응답

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 401 | 없는 이메일, 틀린 비밀번호, 탈퇴 회원 | `{"detail": "이메일 또는 비밀번호가 올바르지 않습니다."}` + `WWW-Authenticate: Bearer`, 쿠키 없음 |
| 422 | `username` 또는 `password` 누락 | 공통 422 형식. `username`은 공개 목록(`PUBLIC_LOCATIONS`)에 없어 `loc`이 `<redacted>`로 표시됨 |
| 500 | 서버 오류 | 공통 500 |

Swagger 화면의 401 옆 "Undocumented"는 라우트에 401 설명을 적지 않아서 보이는 표시이며 동작과 무관하다.

## 6. 테스트

| 구분 | 파일·방법 | 내용 |
| --- | --- | --- |
| 자동 | `tests/test_auth_tokens.py` (10) | 토큰 발급·검증, payload 3항목, 만료 시간, 종류 불일치, 만료·다른 키·위조·항목 누락·잘못된 `sub` |
| 자동 | `tests/test_auth_login.py` (서비스 4) | 성공, PENDING 허용, 실패 4가지 같은 오류, 없는 회원도 비밀번호 확인 실행 |
| 자동 | `tests/test_auth_api.py` (로그인 4) | 200·토큰·쿠키 속성, multipart 요청, 401·쿠키 없음, 422 |
| 수동 (2026-12-09) | Swagger, curl | 아래 표 |

| 확인 | 결과 |
| --- | --- |
| 없는 이메일 (`string`, Swagger 직접 실행) | 401, 같은 메시지, `www-authenticate: Bearer`, 쿠키 없음 |
| 신규 회원(id 8, PENDING) Authorize 로그인 | 성공 |
| 같은 이메일 + 틀린 비밀번호 | 401, 같은 메시지 |
| 탈퇴 회원(id 9 생성 201 → 삭제 204) + 올바른 비밀번호 | 401, 같은 메시지 |
| `curl -F`(multipart) 로그인 | 200, `set-cookie` 속성 4개, `Secure` 없음 |
| 토큰 시각 (13:33:20 UTC 발급) | access `exp` +30분, refresh `exp` +7일, refresh `type` `"refresh"` |

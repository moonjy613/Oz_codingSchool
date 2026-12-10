# Stage 5 로그인·인증 설계 ③ — 로그아웃 + 토큰 갱신(refresh)

| 항목 | 내용 |
| --- | --- |
| 문서 버전 | v1.1 (③ 구현·검증 완료) |
| 기준일 | 2026-12-10 (KST) — v1.0 설계 확정, v1.1 구현·검증 결과 반영 |
| 작성 | 팀장 문지윤 (MJY, Claude와 설계) |
| 기준 코드 | `stage5-auth` `8e3e035` (② 완료) |
| 이전 단계 | [① 로그인·토큰 설계](01_로그인_토큰_설계.md), [② 내 정보·탈퇴 설계](02_내정보_탈퇴_설계.md) |

## 1. 범위

| API | 내용 | 요구사항 |
| --- | --- | --- |
| `POST /api/v1/users/refresh` | refresh token 쿠키로 새 access token 발급 | NFR-USER-001 |
| `POST /api/v1/users/logout` | refresh token 쿠키 삭제 | REQ-USER-003 |

①의 토큰 함수(`create_access_token`, `decode_token`)와 쿠키 설정(`refresh_token`, `Path=/api/v1/users`)을 그대로 쓴다. 관리자 기능은 ④, 권한(403)은 ⑤에서 다룬다.

## 2. 확정한 결정 (2026-12-10)

| # | 항목 | 결정 | 근거 |
| --- | --- | --- | --- |
| 1 | 로그아웃에 인증 요구 | **요구하지 않음. 항상 204** | 프론트는 만료된 토큰으로도 로그아웃을 부르고, 탈퇴 직후에도 부른다. 401을 주면 refresh 실패 → `logout()` → 401이 반복된다(① §10). REQ-USER-003은 "화면에서 로그아웃할 수 있다"로 해석 |
| 2 | 서버 쪽 토큰 무효화 | **하지 않음. 쿠키 삭제만** (① 결정 5 유지) | ERD에 토큰 테이블이 없음. 차단 목록이나 `users.token_version`은 마이그레이션이 필요(②에서 이미 ERD 예외 1건). 한계는 §6에 기록 |
| 3 | refresh 때 refresh token 재발급(rotation) | **하지 않음.** 로그인 후 7일이 지나면 다시 로그인 | 토큰을 저장하지 않으므로 재발급해도 옛 토큰을 막지 못한다. 활동만 하면 무기한 연장되어 탈취 위험만 늘어난다. "Refresh 7일"을 글자 그대로 따름 |
| 4 | refresh 때 회원 확인 | **DB에서 확인.** 회원 없음·비활성 → 401. PENDING은 통과 | 확인하지 않으면 탈퇴 회원이 7일 동안 access token을 받는다. `get_current_user`와 같은 기준. PENDING 허용은 ① 결정 6과 같음 |
| 5 | refresh 실패 시 쿠키 | **401과 함께 쿠키 삭제** | 쓸모없는 쿠키가 남지 않음. 프론트 동작은 같음 |
| 6 | refresh 401 메시지 | **`인증 정보가 유효하지 않습니다.` 재사용** + `WWW-Authenticate: Bearer` | 이유를 구분하지 않는 ① 정책과 같음. 프론트는 refresh 응답 본문을 쓰지 않음 |
| 7 | 쿠키 읽는 방법 | **`Cookie(alias="refresh_token", include_in_schema=False)`** | 테스트하기 쉬움. Swagger에 입력칸이 보이면 브라우저가 쿠키 헤더 조작을 막아 효과가 없으므로 숨긴다. Swagger Authorize로 로그인하면 실제 쿠키가 자동으로 붙는다 |

## 3. 프론트가 기대하는 계약 (`static/apis.js`, `static/app.js`)

| 프론트 동작 | 백엔드 계약 |
| --- | --- |
| `apis.refresh()`, `request()` 안의 refresh: `POST /users/refresh`, Authorization 없음, 본문 없음 | 쿠키만으로 처리. 200 `{"access_token": "...", "token_type": "bearer"}` (로그인과 같은 `TokenResponse`) |
| refresh 실패면 `logout()` | 401 |
| `checkAuth()`: 토큰 없이 `isLoggedIn`만 있으면 refresh | 위와 같음 |
| `apis.logout()`: `request('/users/logout', POST)`, 만료된 Bearer가 붙을 수 있음 | 항상 204. `request()`는 204면 `null`을 반환하고 `logout()`이 정리를 이어간다 |

- `fetch`에 `credentials` 옵션이 없어도 같은 출처 요청이라 쿠키가 전송된다. 쿠키 `Path=/api/v1/users`가 `/refresh`와 `/logout`을 모두 포함한다.
- **프론트 수정 없음.**

## 4. API

### 4-1. `POST /api/v1/users/refresh`

처리 순서:

1. 쿠키 `refresh_token`을 읽는다. 없으면 401.
2. `decode_token(token, REFRESH_TOKEN_TYPE)`. 서명 오류·만료·access token 사용 → 401.
3. `get_user_by_id`로 조회. 회원 없음·`is_active=false` → 401. `role`은 보지 않는다(PENDING 통과).
4. 새 access token(30분)을 발급하고 200을 반환. refresh 쿠키는 건드리지 않는다(결정 3).

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 200 | 성공 | `TokenResponse` |
| 401 | 쿠키 없음, 잘못된·만료된 토큰, access token 사용, 회원 없음·탈퇴 | `{"detail": "인증 정보가 유효하지 않습니다."}` + `WWW-Authenticate: Bearer` + 쿠키 삭제(`Max-Age=0`, `Path=/api/v1/users`) |
| 500 | 서버 오류 | 공통 처리기 |

401과 쿠키 삭제를 함께 보내야 하므로, 예외를 던지지 않고 같은 본문 형식의 `JSONResponse`를 직접 반환한다(FastAPI `HTTPException` 기본 응답과 같은 `{"detail": ...}`).

### 4-2. `POST /api/v1/users/logout`

- 토큰·쿠키 확인 없이 refresh 쿠키를 삭제하고 204를 반환한다. 여러 번 불러도 204.
- Authorization 헤더가 있어도 무시한다(만료·위조여도 204).

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 204 | 항상 | 본문 없음, `Set-Cookie: refresh_token=""; ... Max-Age=0; Path=/api/v1/users; SameSite=lax` |

## 5. 파일 배치

| 파일 | 변경 |
| --- | --- |
| `app/apis/auth.py` | 쿠키 설정·삭제를 helper 2개(`_set_refresh_cookie`, `_delete_refresh_cookie`)로 모으고 `login`·`delete_me`가 사용. `POST /refresh`, `POST /logout` 추가 |
| `app/services/auth.py` | `get_user_from_refresh_token(db, token)`: 위 1~3단계, 실패 시 `InvalidTokenError` |
| `tests/test_auth_refresh_logout.py` (신규) | §7 자동 테스트 |
| `docs/api_specs/user_refresh.md`, `user_logout.md` (신규) | endpoint 명세 (기존 `user_*.md` 형식) |
| `docs/api_specs/user_me_delete.md` | "③ 전에는 405" 안내를 해결됨으로 수정 |

라우트는 auth 라우터에 둔다. auth 라우터가 users 라우터보다 먼저 등록되어 `/users/{user_id}`와 겹치지 않는다(지금 `POST /users/logout`이 405인 원인).

## 6. 알려진 한계 (제출 문서에 기록)

- **로그아웃 후 access token**: 이미 발급된 access token은 만료(최대 30분)까지 유효하다. 프론트는 localStorage에서 지운다.
- **탈취된 refresh token**: 로그아웃해도 서버가 막지 못하므로 만료(로그인 후 최대 7일)까지 유효하다. 비밀번호 변경 후에도 마찬가지(② §4-2).
- **로그아웃 CSRF**: 인증을 요구하지 않으므로 다른 사이트에서 사용자를 로그아웃시킬 수는 있다. 데이터에는 영향이 없다.
- 해결하려면 토큰 저장(차단 목록 또는 `users.token_version`)과 마이그레이션이 필요하다. 이번 과제에서는 하지 않는다(결정 2).

## 7. 완료 확인 계획과 결과 (2026-12-10)

| # | 확인 | 기대 | 결과 |
| --- | --- | --- | --- |
| 1 | 자동: refresh 성공 | 200, 새 access token으로 `/me` 200, 응답에 `Set-Cookie` 갱신 없음 | PASS (`test_auth_refresh_logout.py`) |
| 2 | 자동: refresh 실패 | 쿠키 없음·위조·만료·access token을 쿠키에 넣음·회원 없음·비활성 → 모두 401, 같은 메시지, `WWW-Authenticate`, 쿠키 삭제 헤더 | PASS (빈 쿠키 경우 추가) |
| 3 | 자동: PENDING 회원 refresh | 200 | PASS |
| 4 | 자동: logout | 토큰 없이 204, 만료된 Bearer로 204, 쿠키 삭제 헤더, 두 번 연속 204 | PASS |
| 5 | 자동: 기존 테스트 | 기존 68 + 신규 모두 PASS | PASS 74/74 (`2a27f65`, Codex. 신규 6개, 경우별 subTest) |
| 6 | curl: 로그인 → refresh | 로그인 쿠키로 200, 새 토큰으로 `/me` 200 | PASS (`moonjytest@example.com`) |
| 7 | curl: logout → refresh | logout 응답 `Max-Age=0`. 쿠키 없이 refresh → 401 | PASS |
| 8 | 브라우저(`USE_TEMP_USER=false`): access token 만료 후 **새로고침** | Network에 `me` 401 → `refresh` 200 → `me` 200 | PASS (30분 토큰 만료 후 새로고침. 화면 유지) |
| 9 | 브라우저: 로그아웃 버튼 | 알림 없이 로그인 화면, `/logout` 204, 쿠키 `Max-Age=0`, 새로고침해도 로그인 화면 | PASS (요청에 Bearer가 붙어 있어도 204. 새로고침 시 `me`·`refresh` 요청 없음) |
| 10 | 브라우저: 탈퇴 | 405 알림 없이 로그인 화면 | PASS (`DELETE /me` 401 → `refresh` 200 → `DELETE /me` 204 → `logout` 204) |

실제 실행한 항목만 PASS로 기록했다. 브라우저 확인은 서버를 `ACCESS_TOKEN_EXPIRE_MINUTES=1`(명령 앞 환경변수, `.env` 수정 없음)로 실행하고 `static/app.js`의 `USE_TEMP_USER`를 `false`로 바꿔 진행했으며, 확인 후 `git restore static/app.js`로 원복하고 서버를 평소 설정으로 다시 실행했다.

### 확인 중 알게 된 점

- **8번 방법 변경**: v1.0은 "1분 뒤 화면 이동"이었으나, 현재 access token을 요구하는 API는 `/users/me` 계열뿐이다(환자·진료기록 API 권한은 ⑤). 화면 이동으로는 401이 나지 않으므로 새로고침(`checkAuth()` → `GET /users/me`)으로 확인했다.
- **서버 설정을 바꿔도 이미 발급된 토큰은 그대로**: 1분 설정으로 서버를 다시 켜기 전에 받은 토큰은 30분짜리라 바로 만료되지 않았다. 남은 시간은 Console에서 `localStorage`의 토큰 `exp`로 확인했다.
- **GET 외 요청도 refresh 후 재시도됨 (10번)**: 탈퇴 시점에 1분 토큰이 만료되어 `DELETE /me`가 401 → refresh → 같은 `DELETE` 재시도 204로 처리됐다. 프론트 `request()`가 메서드와 관계없이 재시도함을 확인했다.
- **로그아웃 후 새로고침에는 refresh 요청이 없다**: 프론트 `logout()`이 `token`과 `isLoggedIn`을 모두 지워 `checkAuth()`가 refresh를 시도하지 않는다. "로그아웃 후 refresh 401" 응답 자체는 curl 7번과 자동 테스트로 확인했다.

## 8. 구현 기록 (v1.1)

### 커밋 (`stage5-auth`)

| 커밋 | 내용 |
| --- | --- |
| `075c731` | 설계 문서 v1.0 |
| `2a27f65` | `POST /refresh`, `POST /logout`, 쿠키 helper(`_set_refresh_cookie`, `_delete_refresh_cookie`)로 로그인·탈퇴 통합, `get_user_from_refresh_token`, 테스트 6 |
| `fe1d27d` | 명세 `user_refresh.md`, `user_logout.md`, `user_me_delete.md` 405 안내 수정 |

endpoint 명세: [`api_specs/user_refresh.md`](../api_specs/user_refresh.md), [`api_specs/user_logout.md`](../api_specs/user_logout.md)

### 설계와 달라진 점

- 코드: 없음. 결정 1~7과 §4·§5대로 구현했다.
- 확인 방법: 8번을 "화면 이동"에서 "새로고침"으로 바꿨다(§7 확인 중 알게 된 점).

## 9. ③ 범위 밖에서 발견한 점

- `apis.request`는 refresh 중인 다른 요청을 대기열(`refreshSubscribers`)에 넣는데, refresh가 실패하면 대기열을 비우지 않아 그 요청들이 끝나지 않는다. 로그인 화면으로는 이동하므로 화면상 영향은 작다. ⑥ 프론트 정리 때 후보.

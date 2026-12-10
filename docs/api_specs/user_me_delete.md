# 회원 탈퇴 API 명세

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-USER-009 회원 탈퇴 (Database에서 회원과 관련된 정보 즉시 삭제) |
| 담당 | 문지윤 (`MJY`, moonjy613) |
| 브랜치 | `stage5-auth` |
| 구현 파일 | `app/apis/auth.py`(`delete_me`), `app/services/me.py`(`delete_me`) → `app/services/users.py`(`delete_user`) |
| 설계 근거 | [Stage 5 설계 ②](../stage5_auth/02_내정보_탈퇴_설계.md) §3, §4-3 |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| DELETE | `/api/v1/users/me` | 204 | 401, 500 |

로그인한 본인을 **실제로 삭제**한다. 기존 `DELETE /api/v1/users/{user_id}`와 같은 삭제 함수를 쓴다([`user_delete.md`](user_delete.md) 2026-12-10 변경). 마이페이지 "회원 탈퇴"(`handleDeleteMe`)가 호출한다. 승인 대기(PENDING) 회원도 마이페이지에 들어와 탈퇴할 수 있다.

## 2. 요청

헤더 `Authorization: Bearer <access token>`. 본문 없음.

## 3. 처리 순서

1. 로그인 확인. 실패 시 401.
2. `users` 행 삭제 → commit. 이 회원이 올린 X-Ray의 `xray_images.uploader_id`는 DB가 NULL로 바꾼다(`ON DELETE SET NULL`, 마이그레이션 `7c3e1a9d5b20`). 환자·진료기록·X-Ray 파일·AI 결과는 남는다.
3. refresh token 쿠키 삭제(`Max-Age=0`, `Path=/api/v1/users`).
4. 본문 없이 204.

탈퇴 후 남은 access token은 회원이 없으므로 401이 된다. 같은 이메일·휴대폰으로 다시 가입할 수 있다.

## 4. 응답

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 204 | 탈퇴 성공 | 본문 없음, `Set-Cookie: refresh_token=""; ... Max-Age=0; Path=/api/v1/users; SameSite=lax` |
| 401 | 로그인 안 함, 잘못된·만료된 토큰 | `{"detail": "인증 정보가 유효하지 않습니다."}` |
| 500 | 서버·DB 오류 (rollback) | 공통 500 |

Swagger 화면에는 `Set-Cookie` 응답 헤더가 표시되지 않는다(브라우저가 JavaScript에 숨김). 개발자 도구 Network 탭이나 curl로 확인한다.

## 5. 테스트

| 구분 | 내용 |
| --- | --- |
| 자동 | `tests/test_auth_me.py`: Service가 실제 삭제 함수를 호출, API 204·쿠키 삭제 헤더, 로그인 없이 401 / `tests/test_user_delete.py`: 실제 삭제·commit, 없는 회원·예전 Soft Delete 회원 404, DB 오류 rollback, FK 설정 |
| 수동 Swagger (2026-12-10) | id 12: 204 → 같은 토큰으로 `/me` 401 → 다시 로그인 실패 |
| 수동 브라우저 (2026-12-10) | id 11: 마이페이지에서 탈퇴 → 204, Network 탭에서 `Set-Cookie ... Max-Age=0` 확인, 로그인 화면으로 이동 |
| 수동 (②-0, 2026-12-10) | X-Ray를 올린 회원(id 10) 삭제 204 → `users` 행 없음, `xray_images.uploader_id` NULL, 진료기록 8 유지 / 같은 이메일·휴대폰 재가입 201 |

탈퇴 후 프론트가 `POST /users/logout`을 부르는데, ③ 전에는 이 주소가 기존 `/users/{user_id}` 경로에 걸려 **405**와 "Method Not Allowed" 알림이 뜬다. 프론트는 예외를 잡고 로그인 정보를 지운 뒤 로그인 화면으로 이동한다. ③에서 해결된다.

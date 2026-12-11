# 내 정보 수정 API 명세

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 부서 값이 **실제로 바뀌면** STAFF는 권한이 `PENDING`으로 바뀌어 관리자 재승인이 필요하다. 응답은 그대로 200 `UserResponse`이며 `role`이 `PENDING`으로 온다. 같은 부서를 다시 보내거나 휴대폰만 바꾸면 권한은 그대로다. ADMIN은 부서를 바꿔도 ADMIN, PENDING은 그대로 PENDING. 프론트(`handleUpdateMe`)는 STAFF가 부서를 바꿀 때 확인창을 먼저 띄운다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §6-4.

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-USER-007 로그인 회원 본인의 부서·휴대폰 부분 수정 |
| 담당 | 문지윤 (`MJY`, moonjy613) |
| 브랜치 | `stage5-auth` |
| 구현 파일 | `app/apis/auth.py`(`update_me`), `app/services/me.py`(`update_my_info`), `app/schemas/users.py`(`MyInfoUpdate`) |
| 설계 근거 | [Stage 5 설계 ②](../stage5_auth/02_내정보_탈퇴_설계.md) §4-1 |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| PATCH | `/api/v1/users/me` | 200 | 401, 409, 422, 500 |

로그인한 본인의 부서와 휴대폰 번호를 바꾼다. 주소에 `user_id`가 없어 다른 회원의 정보는 바꿀 수 없다. 마이페이지 "정보 수정"(`static/pages.js`의 `handleUpdateMe`)이 호출한다.

## 2. 요청

헤더 `Authorization: Bearer <access token>`, 본문 JSON

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `department` | string | 선택 | `MEDICAL` / `DEV` / `RESEARCH` |
| `phone_number` | string | 선택 | 최대 20자, 숫자와 `-`만 (Day05 회원 규칙과 같음) |

- 둘 중 1개 이상 필요. 빈 객체 `{}`, 명시적 `null`, 다른 필드(`email`, `name` 등)는 422.
- 보내지 않은 필드는 그대로 둔다.

```json
{"department": "MEDICAL", "phone_number": "010-9999-0012"}
```

## 3. 처리 순서

1. 로그인 확인(`get_current_user`). 실패 시 401.
2. 본문 검증. 실패 시 422.
3. `phone_number`가 있으면 같은 번호를 쓰는 다른 회원이 있는지 확인. 있으면 409. 본인의 현재 번호는 허용.
4. 보낸 항목만 저장 → commit. 동시에 같은 번호가 저장되어 MySQL 중복 오류(1062)가 나도 409.
5. 바뀐 회원 정보를 반환.

## 4. 응답

`200 OK`, `UserResponse` (비밀번호·해시 없음, `updated_at` 갱신)

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 401 | 로그인 안 함, 잘못된·만료된 토큰 | `{"detail": "인증 정보가 유효하지 않습니다."}` |
| 409 | 다른 회원이 쓰는 휴대폰 번호 | `{"detail": "이미 사용 중인 휴대폰 번호입니다."}` |
| 422 | 빈 객체, `null`, 허용하지 않은 필드, 형식 오류 | 공통 422 형식 |

## 5. 테스트

| 구분 | 내용 |
| --- | --- |
| 자동 (`tests/test_auth_me.py`) | Schema 허용 필드·거부 7가지, 보낸 항목만 저장, 본인 번호 허용·타인 번호 409, MySQL 1062 → 409, API 200·422·409, 로그인 없이 401 |
| 수동 Swagger (2026-12-10) | id 8: `{"department": "DEV", "phone_number": "010-9999-0011"}` 200·`updated_at` 기록 / `{}`·`{"name": "x"}`·`{"department": null}` 422 / id 12의 번호 409 |
| 수동 브라우저 (2026-12-10) | 마이페이지에서 부서 "의료진"·전화번호 변경 → "회원 정보가 수정되었습니다." |

부서를 본인이 바꿀 수 있으므로, ⑤에서 "의료인"을 부서 기준으로 정하면 권한 상승 위험이 있다(설계 ② 결정 2).

# 토큰 갱신 API 명세

| 항목 | 내용 |
| --- | --- |
| 요구사항 | NFR-USER-001 JWT 인증·인가 |
| 담당 | 문지윤 (`MJY`, moonjy613) |
| 브랜치 | `stage5-auth` |
| 구현 파일 | `app/apis/auth.py`, `app/services/auth.py` |
| 설계 근거 | [Stage 5 설계 ③](../stage5_auth/03_로그아웃_refresh_설계.md) §4-1, §6 |

## 1. 요약

| 메서드 | 경로 | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| POST | `/api/v1/users/refresh` | 200 | 401, 500 |

로그인 때 받은 refresh token 쿠키로 새 access token을 발급한다.

## 2. 요청

HttpOnly 쿠키 `refresh_token`이 필요하다. 요청 본문과 Authorization 헤더는 필요 없다. 쿠키 입력칸은 Swagger에 표시하지 않는다.

## 3. 처리 순서

1. 쿠키에서 토큰을 읽고 서명·만료·종류(`refresh`)를 검증한다.
2. 토큰의 회원 ID로 조회한다. 회원이 없거나 비활성이면 실패 처리한다. 승인 대기(PENDING) 회원도 통과한다.
3. 새 access token을 발급한다. 기존 refresh 쿠키의 값과 만료 시각은 유지한다.

## 4. 정상 응답

`200 OK`이면 다음 본문을 반환한다. 기본 access token 유효 기간은 30분이며 응답에 `Set-Cookie`는 없다.

```json
{"access_token": "eyJ...", "token_type": "bearer"}
```

## 5. 오류 응답

| 상태 | 경우 | 응답 |
| --- | --- | --- |
| 401 | 쿠키 없음·빈 값, 서명 오류·만료, access token 사용, 회원 없음·비활성 | `{"detail": "인증 정보가 유효하지 않습니다."}`, `WWW-Authenticate: Bearer`, 쿠키 삭제(`Max-Age=0`, `Path=/api/v1/users`) |
| 500 | 서버·DB 오류 | 공통 500 |

## 6. 테스트

| 구분 | 파일·방법 | 내용 |
| --- | --- | --- |
| 자동 | `tests/test_auth_refresh_logout.py` (갱신 4개) | 갱신 성공과 새 토큰으로 `/me` 조회, 갱신 시 쿠키 유지, 토큰·회원 오류별 공통 401과 쿠키 삭제, 승인 대기 회원 갱신 |
| 수동 확인 계획 | curl (설계 §7의 6~7번) | 로그인 쿠키로 갱신 후 `/me` 200, 로그아웃 후 갱신 401 |

## 7. 알려진 한계

갱신해도 refresh token의 만료 시각은 연장되지 않아 기본 7일이 지나면 다시 로그인해야 한다. 로그아웃이나 비밀번호 변경 뒤에도 별도로 복사된 refresh token은 만료까지 사용할 수 있다. 서버에 토큰을 저장하지 않으므로 이를 취소하려면 차단 목록이나 토큰 버전과 마이그레이션이 필요하다.

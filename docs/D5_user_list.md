# 회원 목록 조회 API 명세서 (USER-LIST)

## 1. API 개요

| 항목 | 내용 |
|---|---|
| API 이름 | 회원 목록 조회 API |
| 설명 | 관리자 권한을 가진 사용자가 회원관리 메뉴에서 전체 회원 목록을 조회한다. 이메일 또는 이름 검색과 부서별 필터링을 지원한다. |
| 엔드포인트(Endpoint) | `/api/v1/admin/users` |
| 메서드(Method) | `GET` |
| 인증 필요 여부 | Y |
| 접근 권한 | ADMIN |

## 2. 요청(Request)

### Headers

| Key | Value | 설명 |
|---|---|---|
| Authorization | `Bearer {access_token}` | 로그인한 사용자의 Access Token |

### 본문 필드

| 파라미터명 | 타입 | 필수 (Y / N) | 설명 |
|---|---|---|---|
| 없음 | - | - | GET 요청으로 요청 본문을 사용하지 않음 |

### 쿼리 파라미터

| 쿼리 파라미터명 | 타입 | 필수 (Y / N) | 설명 |
|---|---|---|---|
| keyword | string | N | 이메일 또는 이름 검색 |
| department | string | N | 부서별 필터링 (research, medical, development) |

### 요청 예시

① 전체 회원 조회

```http
GET /api/v1/admin/users
```

② 이메일 또는 이름 검색

```http
GET /api/v1/admin/users?keyword=hong
```

③ 부서별 회원 조회

```http
GET /api/v1/admin/users?department=medical
```

④ 검색 및 부서 필터링 동시 적용

```http
GET /api/v1/admin/users?keyword=hong&department=medical
```

## 3. 응답(Response)

### 성공

- 200 OK

```json
{
  "users": [
    {
      "user_id": 1,
      "email": "hong@example.com",
      "name": "홍길동",
      "department": "medical",
      "gender": "M",
      "phone": "010-1234-5678",
      "is_active": true
    }
  ]
}
```

### 응답 필드

| 필드명 | 타입 | 설명 |
|---|---|---|
| users | array | 조회된 회원 목록 |
| users[].user_id | integer | 회원 고유 ID |
| users[].email | string | 회원 이메일 |
| users[].name | string | 회원 이름 |
| users[].department | string | 부서 (research, medical, development) |
| users[].gender | string | 성별 (M / F) |
| users[].phone | string | 휴대폰 번호 |
| users[].is_active | boolean | 계정 활성화 여부 (true: 활성, false: 비활성) |

### 실패

#### 401 Unauthorized (인증 실패)

Access Token이 없거나 유효하지 않은 경우

```json
{
  "detail": "인증이 필요합니다."
}
```

| 필드명 | 타입 | 설명 |
|---|---|---|
| detail | string | 인증 실패 사유 |

#### 403 Forbidden (권한 부족)

관리자(ADMIN) 권한이 아닌 사용자가 접근한 경우

```json
{
  "detail": "회원 목록을 조회할 권한이 없습니다."
}
```

| 필드명 | 타입 | 설명 |
|---|---|---|
| detail | string | 접근 권한이 없음을 나타내는 오류 메시지 |

#### 422 Unprocessable Entity (요청값 오류)

허용되지 않은 부서 값을 전달한 경우

```json
{
  "detail": [
    {
      "loc": ["query", "department"],
      "msg": "Input should be 'research', 'medical' or 'development'",
      "type": "enum"
    }
  ]
}
```

| 필드명 | 타입 | 설명 |
|---|---|---|
| detail | array | 입력값 검증 오류 목록 |
| detail[].loc | array | 오류가 발생한 위치 |
| detail[].msg | string | 오류 내용 |
| detail[].type | string | 오류 종류 |

#### 500 Internal Server Error (서버 내부 오류)

```json
{
  "detail": "서버 내부 오류가 발생했습니다."
}
```

| 필드명 | 타입 | 설명 |
|---|---|---|
| detail | string | 서버 내부 오류 메시지 |

## 4. 비고

- 관리자(ADMIN) 권한을 가진 사용자만 회원 목록을 조회할 수 있다.
- 일반 사용자(STAFF) 및 승인 대기자(PENDING)는 접근할 수 없다.
- 이메일 또는 이름을 기준으로 회원 검색이 가능하다.
- 부서 필터링은 연구(research), 의료(medical), 개발(development)로 구분한다.
- 검색 조건과 부서 필터는 동시에 적용할 수 있다.
- 응답에는 회원 비밀번호 및 Refresh Token을 포함하지 않는다.
- API 처리 및 응답 시간은 3초 이내를 목표로 한다.
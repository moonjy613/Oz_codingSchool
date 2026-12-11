# Day06 — 환자 관리 및 진료기록 API 통합 명세서

| 항목 | 내용 |
| --- | --- |
| 문서명 | Day06 — 환자 관리 및 진료기록 API 통합 명세서 |
| 버전 | v1.1 (2026-12-11, Stage 5 로그인·권한 반영 안내) |
| 상태 | Final |
| 목적 | 환자 정보와 진료기록(X-Ray 이미지 포함)의 등록·조회·수정·삭제 API 계약과 팀 정책을 한곳에서 확인한다. |
| 적용 범위 | `/api/v1/patients`, `/api/v1/medical-records` 아래 8개 작업 |
| 요구사항 | 6일차 진료기록 사용자 요구사항 정의서 (REQ-PTNT-001~005, REQ-MDR-001~003, NFR-PTNT-001, NFR-MDR-001) |
| 작성 기준 | `day06` 통합 브랜치, 기준 커밋 `cd37fb7` (PR #36 병합) |
| 문서 관계 | 이 문서는 Day06 API의 공식 통합 명세서다. 개별 명세서(`docs/api_specs/patient_*.md`, `record_*.md`)는 담당자별 구현과 검증 이력을 보존한다. 공통 오류 형식은 `docs/5일차_USER_API_설계.md`를 따른다. |

> **v1.1 변경 안내 (2026-12-11, 팀장 MJY)**: 본문은 Day06 제출 당시 내용이다. Stage 5 ⑤에서 아래가 바뀌었다(근거 [Stage 5 설계 ⑤](stage5_auth/05_환자_진료기록_권한_설계.md), 요약 [5일차 문서 §14](5일차_USER_API_설계.md#14-stage-5-로그인인증-추가-v11)).
> - 8개 API 모두 **로그인 필요**. 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, PENDING은 403 `권한이 없습니다.`.
> - **환자 등록·진료기록 등록은 의료인 전용**: 부서 `MEDICAL`인 STAFF, 또는 ADMIN(부서 무관). 그 외 STAFF는 403.
> - 나머지 6개(환자 목록·상세·수정·삭제, 진료기록 목록·상세)는 STAFF·ADMIN.
> - 진료기록 등록의 `uploader_id` Form 필드를 **삭제**했다. 업로더는 로그인 사용자로 저장한다.
> - §13 표의 해결 여부는 "현재" 열에 적었다.

## 1. 개요

Day06에서는 폐렴 환자 관리 백오피스의 핵심 데이터인 **환자**와 **진료기록**을 다루는 API를 구현한다. 진료기록에는 흉부 X-Ray 이미지가 함께 등록되며, 이미지는 요구사항(REQ-MDR-001 비고)에 따라 서버가 실행되는 환경의 로컬 저장소에 저장한다. DB에는 파일이 아니라 이미지 주소만 저장한다.

```mermaid
flowchart LR
    Client["클라이언트 (Swagger)"] --> Router["FastAPI Router"]
    Router --> Schema["Pydantic 요청 검증 · 응답 직렬화"]
    Router --> Service["Service: 업무 규칙 · 트랜잭션"]
    Service --> Repository["Repository: 조회 · 저장 · 삭제"]
    Service --> Files["core/files.py: 이미지 저장 · 삭제"]
    Repository --> DB["MySQL: patients, medical_records, xray_images"]
    Files --> Disk["media/xray-images/"]
    Disk --> Static["/media StaticFiles"]
```

## 2. API 요약

| ID | Method | Endpoint | 기능 | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- | --- | --- |
| REQ-PTNT-001 | POST | `/api/v1/patients` | 환자 등록 | 201 | 422, 500 |
| REQ-PTNT-002 | GET | `/api/v1/patients` | 환자 목록 (검색·필터) | 200 | 422, 500 |
| REQ-PTNT-003 | GET | `/api/v1/patients/{patient_id}` | 환자 상세 | 200 | 404, 422, 500 |
| REQ-PTNT-004 | PATCH | `/api/v1/patients/{patient_id}` | 환자 정보 수정 | 200 | 404, 422, 500 |
| REQ-PTNT-005 | DELETE | `/api/v1/patients/{patient_id}` | 환자 삭제 (영구, 연쇄) | 204 | 404, 422, 500 |
| REQ-MDR-001 | POST | `/api/v1/medical-records` | 진료기록 등록 (X-Ray 업로드) | 201 | 404, 409, 422, 500 |
| REQ-MDR-002 | GET | `/api/v1/patients/{patient_id}/medical-records` | 환자별 진료기록 목록 | 200 | 404, 422, 500 |
| REQ-MDR-003 | GET | `/api/v1/medical-records/{record_id}` | 진료기록 상세 | 200 | 404, 422, 500 |

경로는 템플릿 프론트(`static/apis.js`)가 호출하는 주소와 같게 맞췄다.

## 3. 데이터 모델

Stage 4에서 만든 테이블을 그대로 사용한다. Day06에서 새 마이그레이션은 없다 (Alembic revision `2e8404b01b74`).

| 테이블 | 사용 컬럼 | API 필드와의 관계 |
| --- | --- | --- |
| `patients` | `id`, `name String(30)`, `age SmallInteger`, `gender Enum(M,F)`, `phone String(11)`, `created_at`, `updated_at` | API 필드 `phone_number` ↔ DB 컬럼 `phone` |
| `medical_records` | `id`, `patient_id → patients.id`, `chart_number String(50) UNIQUE`, `symptoms Text`, `created_at`, `updated_at` | |
| `xray_images` | `id`, `record_id → medical_records.id`, `uploader_id → users.id (NOT NULL)`, `image_url String(2048)`, `shooting_datetime (NOT NULL)`, `created_at` | 응답 필드 `xray_image_url` ← `image_url` |
| `ai_analysis_results` | `record_id → medical_records.id` (`ON DELETE CASCADE`) | Day06에서 직접 사용하지 않음 |

외래키 삭제 규칙: `medical_records.patient_id`와 `xray_images.record_id`에는 `ON DELETE CASCADE`가 없고, `ai_analysis_results.record_id`에만 있다. 그래서 환자 삭제의 연쇄 삭제는 Service 코드가 순서대로 처리한다 (8장).

## 4. 공통 업무 정책

1. 환자 삭제는 **영구 삭제**다. 해당 환자의 진료기록, X-Ray 이미지 정보, 저장된 이미지 파일을 함께 지운다. 회원 탈퇴(Day05 Soft Delete)와 정책이 다르며, 요구사항 REQ-PTNT-005를 따른다.
2. 업무 오류 메시지는 한국어로 반환한다. 공통 `422`·`500` 응답은 Day05 계약을 따른다.
3. 목록 응답은 최근 등록 순(`id` 내림차순)이다. 페이지네이션은 요구사항에 없어 제공하지 않는다.
4. 진료기록 목록의 증상은 서버에서 100자를 넘으면 앞 100자 + `...`로 줄인다. 전체 증상은 상세 조회에서 반환한다.
5. 로그인·권한 검사는 아직 구현하지 않았다 (13장).

## 5. 공통 요청 검증

| 항목 | 규칙 | 실패 |
| --- | --- | --- |
| `name` | 앞뒤 공백 제거 후 1~30자 | 422 |
| `age` | 정수 0~150 | 422 |
| `gender` | `M` / `F` (회원 API와 같음) | 422 |
| `phone_number` | 숫자만 10~11자리 (하이픈 없음) | 422 |
| `min_age`, `max_age` | 각각 0~150, `min_age` ≤ `max_age` | 422 |
| `chart_number` | 1~50자, 중복 불가 | 422 / 409 |
| `symptoms` | 1자 이상 | 422 |
| `xray_image` | `.png` `.jpg` `.jpeg` (대소문자 무시) | 422 |
| `uploader_id` | 존재하는 활성 회원 | 404 |

환자 수정(PATCH)은 `name`, `phone_number`만 받는다. 보낸 필드만 수정하고(생략은 기존 값 유지), 빈 객체 `{}`와 명시적 `null`, 다른 필드(`age` 등)는 `422`다. Day05 회원 PATCH 규칙과 같다.

## 6. API 상세

### API 1. 환자 등록 (REQ-PTNT-001)

`POST /api/v1/patients` · `application/json`

```json
{ "name": "김환자", "age": 45, "gender": "M", "phone_number": "01012345678" }
```

- **정상** — `201 Created`

```json
{
  "id": 1,
  "name": "김환자",
  "age": 45,
  "gender": "M",
  "phone_number": "01012345678",
  "created_at": "2026-12-07T16:47:17",
  "updated_at": null
}
```

- **오류** — 검증 실패 `422`, 예상 밖 오류 `500`
- 개별 명세: `docs/api_specs/patient_create.md`

### API 2. 환자 목록 (REQ-PTNT-002)

`GET /api/v1/patients`

| Query | 타입 | 설명 |
| --- | --- | --- |
| `name` | string | 이름에 포함되면 검색 (부분 일치) |
| `gender` | `M` / `F` | 성별 필터 |
| `min_age` | int | 이 나이 이상 (경계 포함) |
| `max_age` | int | 이 나이 이하 (경계 포함) |

- 모두 선택이며, 함께 보내면 AND 조건이다. 아무것도 보내지 않으면 전체 목록이다.
- **정상** — `200 OK`, API 1 응답 형식의 배열. 일치하는 환자가 없으면 `[]`
- **오류** — `min_age > max_age` 등 잘못된 쿼리 `422`
- 개별 명세: `docs/api_specs/patient_list.md`

### API 3. 환자 상세 (REQ-PTNT-003)

`GET /api/v1/patients/{patient_id}`

- **정상** — `200 OK`. 요구사항의 확인 가능 항목(이름, 성별, 연락처, 나이)에 화면 이동용 `id`를 더했다.

```json
{ "id": 1, "name": "김환자", "age": 45, "gender": "M", "phone_number": "01012345678" }
```

- **오류** — 없는 환자 `404` (`{"detail": "환자를 찾을 수 없습니다."}`), 정수가 아닌 ID `422`
- 개별 명세: `docs/api_specs/patient_detail.md`

### API 4. 환자 정보 수정 (REQ-PTNT-004)

`PATCH /api/v1/patients/{patient_id}` · `application/json`

```json
{ "name": "김수정", "phone_number": "01098765432" }
```

- **정상** — `200 OK`, 수정된 환자 (API 1 형식)
- **오류** — 없는 환자 `404`, 검증 실패 `422` (5장)
- 개별 명세: `docs/api_specs/patient_update.md`

### API 5. 환자 삭제 (REQ-PTNT-005)

`DELETE /api/v1/patients/{patient_id}`

- **정상** — `204 No Content`, 본문 0바이트
- **오류** — 없는 환자·재삭제 `404`, 정수가 아닌 ID `422`
- 연관 데이터와 이미지 파일을 함께 지운다 (8장). 확인 팝업("관련 데이터가 모두 삭제됩니다")은 프론트 담당이며, 서버는 요청이 오면 바로 삭제한다.

### API 6. 진료기록 등록 (REQ-MDR-001)

`POST /api/v1/medical-records` · `multipart/form-data`

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `patient_id` | int | Y | 환자 고유 ID |
| `chart_number` | string | Y | 진료 차트 넘버 (1~50자, 중복 불가) |
| `symptoms` | string | Y | 진료된 증상 |
| `xray_image` | file | Y | 흉부 X-Ray 이미지 (`.png` `.jpg` `.jpeg`) |
| ~~`uploader_id`~~ | ~~int~~ | ~~Y~~ | ~~업로드한 회원 ID (로그인 구현 전 임시 필드, 13장)~~ → **v1.1: 삭제.** 로그인 사용자로 저장 |

- **정상** — `201 Created`

```json
{
  "id": 1,
  "patient_id": 1,
  "chart_number": "20261207-0001",
  "symptoms": "발열, 기침, 황록색 객담",
  "xray_image_url": "/media/xray-images/7a1a9ea52cd646d0b934e33f2e4566eb.png",
  "created_at": "2026-12-07T16:36:00"
}
```

- `xray_image_url`을 서버 주소 뒤에 붙이면(`http://127.0.0.1:8000/media/xray-images/...`) 이미지를 바로 볼 수 있다.
- **오류** — 없는 환자 `404` `환자를 찾을 수 없습니다.` / 없는 회원 `404` `회원을 찾을 수 없습니다.` / 차트 중복 `409` `이미 등록된 차트 넘버입니다.` / 허용되지 않는 확장자 `422` `png, jpg, jpeg 이미지만 업로드할 수 있습니다.` / 필수 필드 누락 `422`

### API 7. 환자별 진료기록 목록 (REQ-MDR-002)

`GET /api/v1/patients/{patient_id}/medical-records`

- **정상** — `200 OK`, 최근 순. 기록이 없는 환자는 `[]`

```json
[
  {
    "id": 1,
    "chart_number": "20261207-0001",
    "symptoms": "앞 100자까지만 보이고 넘으면 ...",
    "created_at": "2026-12-07T16:36:00"
  }
]
```

- **오류** — 없는 환자 `404` `환자를 찾을 수 없습니다.`
- 개별 명세: `docs/api_specs/record_list.md`

### API 8. 진료기록 상세 (REQ-MDR-003)

`GET /api/v1/medical-records/{record_id}`

- **정상** — `200 OK`, API 6 응답과 같은 형식 (증상 전체 + `xray_image_url`)
- **오류** — 없는 진료기록 `404` `진료기록을 찾을 수 없습니다.`
- 개별 명세: `docs/api_specs/record_detail.md`

## 7. 공통 오류 처리

| HTTP 상태 | 조건 | `detail` |
| --- | --- | --- |
| 404 | 환자 없음 | `환자를 찾을 수 없습니다.` |
| 404 | 진료기록 없음 | `진료기록을 찾을 수 없습니다.` |
| 404 | 업로더 회원 없음·탈퇴 | `회원을 찾을 수 없습니다.` |
| 409 | 차트 넘버 중복 | `이미 등록된 차트 넘버입니다.` |
| 422 | 이미지 확장자 | `png, jpg, jpeg 이미지만 업로드할 수 있습니다.` |
| 422 | Pydantic 요청 검증 실패 | Day05 공통 `422` 형식 |
| 500 | 예상 밖 오류 | Day05 공통 `500` 형식 |

이미지 확장자 `422`는 업무 오류라 `{"detail": "..."}` 형태이고, Pydantic 검증 `422`와 응답 모양이 다르다. Pydantic 검증 `422`의 `loc`는 Day05 공통 처리기가 필드 이름을 `<redacted>`로 가린다 (예: 경로 ID에 `abc` → `["path", "<redacted>"]`).

## 8. X-Ray 이미지 저장과 삭제 흐름

### 진료기록 등록 순서

```
① 환자 확인 → 없으면 404
② 업로더(활성 회원) 확인 → 없으면 404
③ 차트 넘버 중복 확인 → 있으면 409
④ 확장자 확인 후 파일 저장 (media/xray-images/<UUID>.<확장자>) → 허용 안 되면 422, 파일 생성 안 함
⑤ medical_records 1행 + xray_images 1행 저장 후 commit
   실패하면 rollback + ④에서 저장한 파일 삭제
```

- 확인(①~③)을 파일 저장보다 먼저 해서, 실패한 요청이 디스크에 파일을 남기지 않게 했다.
- DB `rollback`은 디스크 파일을 되돌리지 못하므로 ⑤에서 실패하면 파일을 직접 지운다.
- 파일 이름은 UUID로 바꿔 같은 이름의 덮어쓰기와 원래 파일 이름(개인정보 포함 가능)의 노출을 막는다.
- `media/`는 `.gitignore`에 포함되어 환자 이미지가 저장소에 올라가지 않는다.

### 환자 삭제 순서

```
① 환자 확인 → 없으면 404
② 삭제할 이미지 주소를 먼저 조회해 둔다
③ 한 트랜잭션에서 xray_images → medical_records → patients 순서로 삭제
   (ai_analysis_results는 medical_records 삭제 시 DB CASCADE)
④ commit 성공 후 실제 이미지 파일 삭제
```

- 외래키 때문에 자식 행부터 지운다.
- 파일 삭제를 commit 뒤에 해서, DB 삭제가 실패했을 때 기록은 남고 사진만 사라지는 상황을 막는다.

## 9. 계층별 구성

| 파일 | 역할 |
| --- | --- |
| `app/apis/patients.py`, `app/apis/medical_records.py` | 라우터, 서비스 예외 → HTTP 오류 변환 |
| `app/schemas/patients.py`, `app/schemas/medical_records.py` | 요청 검증, 응답 모양 (`phone` → `phone_number` 변환 포함) |
| `app/services/patients.py`, `app/services/medical_records.py` | 업무 규칙, 404·409 판단, commit·rollback, 증상 줄이기 |
| `app/repositories/patients.py`, `app/repositories/medical_records.py` | DB 조회·저장·삭제 (commit은 하지 않음) |
| `app/core/files.py` | X-Ray 이미지 저장·삭제 도우미 |
| `app/core/exceptions.py` | `PatientNotFoundError`, `MedicalRecordNotFoundError`, `DuplicateChartNumberError`, `InvalidImageExtensionError` |
| `app/main.py` | 라우터 등록 (`/media` StaticFiles는 기존 템플릿 설정) |

## 10. 테스트 및 검증

| 범위 | 결과 | 근거 |
| --- | --- | --- |
| 기존 자동 테스트 | 25개 통과 (각 PR 검토 시) | `unittest discover` |
| 환자 등록·수정 | 201, 422(나이·성별·연락처·이름), 200 부분 수정, 404 확인 | PR #32 검토 |
| 환자 목록·상세 | 200, 422(나이 범위 역전), 404 확인 | PR #30 검토 |
| 환자 삭제 | 204, 삭제 후 조회·재삭제·없는 환자 404, 진료기록·X-Ray 행·이미지 파일 삭제, 다른 환자 유지 | 로컬 테스트 |
| 진료기록 등록 | 201, 브라우저 이미지 확인, 409, 404(환자·회원), 422(txt), 실패 후 파일 수 불변 | Swagger 테스트 |
| 진료기록 목록·상세 | 200 최근 순, 기록 없는 환자 `[]`, 증상 99·100·101·150자 경계(100자 초과만 `...`), 상세 전체 증상·이미지 URL 200, 없는 환자·기록 404, 정수가 아닌 ID 422 | PR #33 검토 |
| 통합 검증 (`day06`) | OpenAPI 8개 계약 확인, 전체 흐름 HTTP 요청 24개와 파일 수 확인 2개 모두 통과, 500 없음 | 통합 검증 (`cd37fb7`) |
| NFR 3초 응답 | 로컬 TestClient 단건 요청 24개 전부 3초 이내 (최대 23.189ms, 평균 6.952ms). 동시 접속·부하 조건은 미측정 | 통합 검증 |

### 통합 검증 결과 (`day06` · `cd37fb7`)

검증 순서: 회원 확인 → 환자 3명 등록 → 목록 검색·필터 → 상세 → 연락처 수정 → 진료기록 2건 등록(증상 150자·50자)과 오류 3건 → 목록·상세·이미지 확인 → 환자 삭제 → 연관 데이터·이미지 삭제 확인.

| 검증 항목 | 결과 |
| --- | --- |
| 통합 기준 | `day06` · `cd37fb7`, 앱 import 성공, 기존 테스트 25개 통과, `TODO`·`NotImplementedError` 0건 |
| OpenAPI | 환자·진료기록 API 8개의 경로·메서드·성공 코드와 진료기록 등록 `multipart/form-data` 확인 |
| 환자 API | 등록 201 ×3, 이름 검색·성별·나이 범위(경계 포함) 필터, 나이 범위 역전 422, `id` 내림차순, 상세 5개 필드, 연락처 수정 후 `updated_at` 갱신 |
| 진료기록 API | 등록 201 ×2, 차트 중복 409, 없는 환자 404, `.txt` 422 (실패 요청 뒤 파일 수 불변), 목록 최근 순·100자 + `...`, 상세 전체 증상, 이미지 URL 200·바이트 일치 |
| 연쇄 삭제 | 환자 삭제 204 → 환자·진료기록 2건 모두 404, 이미지 파일 수 `2 → 4 → 2` |
| 응답 시간 | HTTP 24개 모두 3초 이내, 최대 23.189ms, 평균 6.952ms (로컬 TestClient) |

## 11. 실행 및 테스트

```bash
docker compose up -d mysql
uv run --no-sync alembic current
uv run --no-sync fastapi dev app/main.py
```

`http://127.0.0.1:8000/docs`에서 확인한다. 진료기록 등록은 Swagger의 파일 선택 칸으로 이미지를 올린다. `uploader_id`에는 `POST /api/v1/users`로 만든 활성 회원 ID를 넣는다.

## 12. 참고 명세와 기여

| 담당 | 기능 | 개별 명세 | PR |
| --- | --- | --- | --- |
| 전신애 (JSA) | 환자 등록·수정 | `patient_create.md`, `patient_update.md` | #32 |
| 김지혜 (KJH) | 환자 목록·상세 | `patient_list.md`, `patient_detail.md` | #30 |
| 권지수 (KJS) | 진료기록 목록·상세 | `record_list.md`, `record_detail.md` | #33 |
| 문지윤 (MJY) | 공통 뼈대, 진료기록 등록, 환자 삭제, 통합 | 이 문서 | #31, #36 (#35) |
| 김지혜 (KJH) | 목록·상세 명세 확인 표 보완 | `patient_list.md`, `patient_detail.md` | #34 |

환자 삭제는 #35에서 base를 `main`으로 잘못 선택해 `main`에 먼저 병합되었고, 같은 커밋을 #36으로 `day06`에 다시 반영했다. `day06` → `main` 병합 시 같은 커밋으로 합쳐진다.

## 13. 요구사항 대비 미구현·차이

| # | 항목 | 내용 | 후속 | 현재 (2026-12-11) |
| --- | --- | --- | --- | --- |
| 1 | 로그인·권한 | 요구사항의 "사내 의료인 역할"(등록), "로그인된 개발진·의료 실무진·연구진"(조회·수정·삭제) 조건을 검사하지 않는다. 로그인·JWT가 아직 없다 (Day05와 같은 원인). | 로그인 구현 단계 | 해결 (Stage 5 ⑤): 등록은 의료인, 나머지는 STAFF·ADMIN |
| 2 | `uploader_id` 임시 필드 | `xray_images.uploader_id`가 NOT NULL이라 로그인 전까지 Form 필드로 받는다. | 로그인 구현 시 토큰 사용자로 교체 | 해결 (Stage 5 ⑤): Form 필드 삭제, 로그인 사용자로 저장. `uploader_id`는 회원 삭제 시 NULL(②-0) |
| 3 | `shooting_datetime` | DB 필수 컬럼이지만 요구사항 입력 항목에 없어 등록 시각으로 저장한다 (설계 예외). | 촬영 일시 입력 요구 시 변경 | 변경 없음 |
| 4 | 삭제 정책 | 환자는 영구 삭제(요구사항), 회원은 Soft Delete(Day05)로 정책이 다르다. 연쇄 삭제는 DB CASCADE가 아니라 Service 코드에서 처리한다. | 마이그레이션 필요 시 CASCADE 추가 검토 | 회원도 실제 삭제로 변경(Stage 5 ②-0). 환자 연쇄 삭제 방식은 그대로 |
| 5 | 템플릿 프론트 차이 | 프론트는 성별 `male`/`female`, 회원가입 `POST /users/signup`, 진료기록 등록에 `uploader_id` 미전송, 로그인 토큰을 전제로 한다. 우리 API는 `M`/`F`, `POST /users`, `uploader_id` 필수, 로그인 없음이라 **프론트 화면에서는 동작하지 않는다.** 이번 검증은 Swagger 기준이다. | 프론트 연동 단계 | 해결 (Day08 프론트 연결 + Stage 5 ①~⑥): 프론트 화면에서 동작 |
| 6 | 같은 값 PATCH | 실제로 값이 바뀌지 않은 PATCH는 `updated_at`을 갱신하지 않는다 (SQLAlchemy 기본 동작). | 필요 시 명시 갱신 | 변경 없음 |
| 7 | 이름 검색 와일드카드 | 이름에 `%`, `_`를 넣으면 LIKE 와일드카드로 해석된다. | `contains(..., autoescape=True)` 적용 검토 | 변경 없음 |
| 8 | AI 분석 결과 연쇄 삭제 | DB CASCADE로 보장되지만 분석 데이터가 없어 실행으로는 미확인이다. | AI 분석 Stage에서 확인 | 변경 없음 |
| 9 | NFR 3초 | 로컬 단건 요청은 최대 23ms로 기준을 충족했지만, 동시 접속·부하 조건은 측정하지 않았다. | 성능 측정 시 | 변경 없음 |
| 10 | 마감일 | 공식 과제 마감일은 비어 있다. 팀 내부 PR 마감은 2026-12-07 18:00. | — | — |

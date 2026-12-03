# Day 04 - DB Model & Migration

## 1. 과제 목적

- ERD를 기반으로 SQLAlchemy ORM을 활용하여 DB 모델 작성
- Primary Key, Foreign Key 및 컬럼별 제약조건 설정
- Alembic을 활용한 Database Migration 수행
- GitHub PR을 통한 코드 리뷰 및 협업

## 2. 팀원별 업무 분담

통합 브랜치: `day04`

| 담당자 | 테이블 | 작업 브랜치 | 모델 파일 |
|---|---|---|---|
| 김지혜 | users | `d4-users` | `app/models/users.py` |
| 권지수 | ai_analysis_results | `d4-ai_analysis_results` | `app/models/ai_analysis_results.py` |
| 전신애 | patients | `d4-patients` | `app/models/patients.py` |
| 문지윤 | medical_records | `d4-medical_records` | `app/models/medical_records.py` |
| 문지윤 | xray_images | `d4-xray_images` | `app/models/xray_images.py` |

## 3. 공통 작업 환경

- ORM: SQLAlchemy
- Migration: Alembic
- 공통 Base: `app/models/base.py`
- 통합 브랜치: `day04`
- 최종 브랜치: `main`


모든 모델은 공통 Base를 import하여 작성합니다.

```python
from app.models.base import Base
```

## 4. 팀원별 작업 절차

### 4-1. 최신 day04 브랜치 가져오기

```bash
git status
git fetch origin
git switch day04
git pull origin day04
```

### 4-2. 개인 작업 브랜치 생성

```bash
git switch -c 본인브랜치명
```

### 4-3. 모델 작성 및 Push

ERD를 참고하여 본인이 담당하는 모델 파일을 작성합니다.

```bash
git status
git add app/models/본인파일명.py
git commit -m "feat: add database model"
git push -u origin 본인브랜치명
```

### 4-4. Pull Request 생성

- Base: `day04`
- Compare: 본인 작업 브랜치
- PR 설명란에 주요 컬럼 및 제약조건 설정 이유 작성
- 팀장 또는 다른 팀원의 코드 리뷰 및 Approve 후 Merge

## 5. 협업 규칙

- 각자 담당하는 모델 파일만 생성 및 수정합니다.
- ERD에 명시된 테이블명과 컬럼명을 준수합니다.
- 공통 Base를 중복 생성하거나 임의로 수정하지 않습니다.
- Foreign Key의 데이터 타입은 참조하는 PK와 확인합니다.
- `app/models/__init__.py`는 팀장이 통합 관리합니다.
- Alembic Migration 생성 및 실행은 팀장이 진행합니다.
- 개인 브랜치를 `main`에 직접 Merge하지 않습니다.

## 6. GitHub 협업 흐름

```mermaid
flowchart TD
    A[main] --> B[day04]
    B --> C[d4-users]
    B --> D[d4-ai_analysis_results]
    B --> E[d4-patients]
    B --> F[d4-medical_records]
    B --> G[d4-xray_images]

    C --> H[PR 및 코드 리뷰]
    D --> H
    E --> H
    F --> H
    G --> H

    H --> I[day04 통합 Merge]
    I --> J[Alembic Migration]
    J --> K[DB Viewer 검증]
    K --> L[최종 PR 및 Approve]
    L --> M[main Merge]
```

## 7. 팀장 담당 업무

- [ ] day04 통합 브랜치 생성
- [ ] 공통 Base 설정 및 공유
- [ ] 팀원별 업무 및 브랜치 지정
- [ ] 개별 PR 코드 리뷰 및 Merge
- [ ] 전체 모델 ERD 대조 검토
- [ ] 모델 import 및 __init__.py 정리
- [ ] Alembic Migration 생성 및 실행
- [ ] DB Viewer에서 스키마 검증
- [ ] DB 스키마 확인 이미지 첨부
- [ ] day04 → main 최종 PR 및 Merge

## 8. 과제 결과

### DB Migration 결과

추후 작성 예정

### DB Viewer 스키마 확인

추후 이미지 첨부 예정

### 최종 PR

추후 링크 첨부 예정

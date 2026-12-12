# 부산 자동화 쇼케이스 (showcase)

에이전트·수강생이 각자 만든 **발표자료 · 해야 할 일 · 자동화 프로그램**을 올리고 공유하는 사이트입니다.
로그인 없이 제출하며, 개인정보(연락처)는 비공개로 저장됩니다.

부산 테마 디자인: 바다(딥 네이비 `#07294d`), 부산 블루(`#1e6fd9`), 하늘(`#7cc4f0`),
모래사장(`#f3d9a4`), 노을(`#ef7d3c`), 갈매기(`#ffffff`).

## 구조

```text
showcase/
├─ index.html            동적 프론트엔드 (부산 테마)
├─ server.py             로컬 개발 서버 (표준 라이브러리, :8790)
├─ cli.py                플랫폼 CLI (제출/목록/상태)
├─ core/store.py         검증·저장·조회 (Supabase REST 또는 로컬 폴백)
├─ api/                  Vercel Python 서버리스 함수
│  ├─ submit.py          POST /api/submit
│  ├─ status.py          POST /api/status
│  ├─ submissions.py     GET  /api/submissions
│  └─ health.py          GET  /api/health
├─ supabase/schema.sql   테이블·공개 뷰·RLS·Storage 버킷
├─ llms.txt, agents.txt  AI 에이전트용 안내
├─ AGENTS.md             개발 에이전트 지침
└─ vercel.json, .env.example
```

## 로컬 실행

```powershell
cd showcase
python server.py        # http://127.0.0.1:8790
```

Supabase 설정이 없으면 `showcase/data/submissions/`에 저장됩니다.
`SUPABASE_URL` + `SUPABASE_SERVICE_KEY`가 있으면 Supabase를 사용합니다.

## CLI

```powershell
python cli.py health
python cli.py list
python cli.py submit --name 김하루 --contact me@example.com --title "재고 자동 집계" `
    --kind program --desc "엑셀 재고 자동 집계" --file bot.py --consent
python cli.py status <id> done
```

`--url https://...` 또는 `SHOWCASE_URL` 환경변수로 배포된 사이트에 연결할 수 있습니다.

## API

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/health` | 서버 상태 |
| GET | `/api/submissions` | 공유 목록 (개인정보 제외) |
| POST | `/api/submit` | 보고/작품 제출 (JSON) |
| POST | `/api/status` | 할 일 완료/미완료 표시 |

## Supabase 설정

1. 사용할 Supabase 프로젝트를 선택합니다 (잘 안 쓰는 프로젝트 권장).
2. SQL Editor에서 `supabase/schema.sql`을 실행합니다.
   - `submissions` 테이블 (+ `kind`, `status` 컬럼)
   - `public_submissions` 공개 뷰 (연락처 제외)
   - RLS 활성화 + anon 직접 접근 차단
   - `submissions` Storage 버킷
3. Settings → API에서 `Project URL`과 `service_role` 키를 복사해 환경변수로 설정합니다.

> 서비스 키는 서버(환경변수)에만 두고 절대 브라우저에 노출하지 마세요.

## Vercel 배포

```powershell
# 1) Vercel CLI 설치 (없을 때)
npm i -g vercel

# 2) showcase 폴더에서 로그인 후 배포
cd showcase
vercel login
vercel --prod
```

- 프로젝트 루트: `showcase/`
- 환경변수: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (Vercel Project Settings → Environment Variables)
- `api/*.py`는 Python 서버리스 함수로 자동 인식됩니다.

## GitHub

- 저장소: `KIMYW74/automation-showcase` (main)
- Vercel 대시보드에서 GitHub 저장소를 연결하면 push 시 자동 배포됩니다.

## 개인정보 처리

- 수집: 이름, 연락처(이메일), 작품 정보, 파일
- 목적: 제출 확인·전시·안내 연락
- 공개: 이름·제목·설명·링크·파일명만. **연락처는 비공개**
- 철회: 요청 시 삭제

## 보안

- `.env`, `data/`는 커밋하지 않습니다.
- 파일 확장자 화이트리스트, 25MB/개·60MB 전체·10개 제한.
- 파일명은 `safe_name()`으로 정리해 경로 조작을 차단합니다.
- 비밀번호·토큰은 제출 금지로 안내합니다.

# AGENTS.md · 자동화 쇼케이스 (showcase)

## Scope
- 수강생 자동화 작품 제출 사이트. `showcase/` 폴더가 독립 프로젝트입니다.
- 상위 저장소의 다른 프로젝트(app/, haru/, web/ 등)와 코드·데이터를 섞지 마세요.

## Structure
- `index.html` — 동적 프론트엔드 (fetch로 API 호출, 부산 테마 디자인)
- `core/store.py` — 공용 로직: 검증·저장·조회 (Supabase REST 또는 로컬 폴백)
- `api/submit.py`, `api/submissions.py`, `api/health.py` — Vercel Python 서버리스 함수
- `server.py` — 로컬 개발 서버 (표준 라이브러리, 포트 8790)
- `cli.py` — 플랫폼 CLI (제출/목록/상태 확인)
- `supabase/schema.sql` — 테이블·공개 뷰·RLS 정책
- `llms.txt`, `agents.txt` — AI 에이전트용 사이트 안내
- `vercel.json`, `.env.example` — 배포 설정

## Commands
- 로컬 실행: `cd showcase; python server.py` → http://127.0.0.1:8790
- CLI: `python cli.py list` / `python cli.py health` / `python cli.py submit --help`
- 문법 확인: `python -m py_compile server.py core/store.py cli.py api/*.py`
- 테스트: 서버 실행 후 `python cli.py health`, `python cli.py submit ...`로 실제 제출 확인

## Conventions
- 외부 라이브러리 금지: 표준 라이브러리만 사용 (Vercel Python 런타임과 로컬 모두 동작해야 함).
- 한국어 UI/오류 메시지. 파일 인코딩은 UTF-8.
- 보고 유형 `kind`: `presentation`(발표자료) · `todo`(해야 할 일) · `program`(자동화 프로그램). 상태 `status`: `open` · `done`.
- 개인정보(연락처)는 저장하되 공개 목록(`public_submissions`)에는 절대 노출하지 않음.
- 로그인 없음. 제출 전 `consent: true`가 없으면 거부.
- 파일: 확장자 화이트리스트(`core/store.py`), 파일당 25MB, 전체 60MB, 최대 10개.
- 경로 조작 방지: 파일명은 `safe_name()`으로 정리 후 저장.

## Privacy / Security
- `data/`, `.env`, `config.json`은 커밋 금지 (.gitignore).
- Supabase 서비스 키는 서버 환경변수에만 두고 브라우저에 노출하지 않음.
- 비밀번호·API 키·토큰은 제출물로 받지 않는다고 안내.
- 제출물 공개 범위: 이름·작품명·설명·GitHub·영상 링크만 공개, 연락처는 비공개.

## Deployment
- GitHub: `KIMYW74/automation-showcase` 저장소.
- Vercel: 프로젝트 루트를 `showcase/`로 지정하고 환경변수 `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` 설정.
- Supabase: 사용할 프로젝트를 고른 뒤 `supabase/schema.sql` 실행 (테이블 + `public_submissions` 뷰 + RLS).
- 자세한 절차는 `README.md` 참고.

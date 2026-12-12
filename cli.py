# -*- coding: utf-8 -*-
"""자동화 쇼케이스 플랫폼 CLI.

사용 예:
  python cli.py health
  python cli.py list
  python cli.py submit --name 김하루 --contact me@example.com --title "재고 자동 집계" \
      --kind program \
      --desc "엑셀 재고를 자동 집계합니다" --github https://github.com/user/repo \
      --file bot.py --file demo.mp4 --consent
  python cli.py status <id> done
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = os.environ.get("SHOWCASE_URL", "http://127.0.0.1:8790")
MAX_FILE = 25 * 1024 * 1024


def request_json(base, path, payload=None, method=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        method=method or ("POST" if data else "GET"),
        headers={"Content-Type": "application/json", "User-Agent": "showcase-cli/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": raw}
    except urllib.error.URLError as e:
        return 0, {"error": f"서버에 연결할 수 없습니다: {base} ({e.reason})"}


def cmd_health(args):
    status, data = request_json(args.url, "/api/health")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if status == 200 else 1


def cmd_list(args):
    status, data = request_json(args.url, "/api/submissions")
    if status != 200:
        print("오류:", data.get("error") or data, file=sys.stderr)
        return 1
    items = data.get("submissions") or []
    if not items:
        print("제출된 작품이 없습니다.")
        return 0
    print(f"공유된 보고 {len(items)}개")
    for w in items:
        kind = {"presentation": "발표자료", "todo": "할 일", "program": "자동화"}.get(w.get("kind") or "presentation", w.get("kind"))
        status = " ✓완료" if w.get("status") == "done" else ""
        print(f"- [{w.get('created_at','')[:10]}] ({kind}){status} {w.get('title','')} · {w.get('name','')}"
              + (f" · {w.get('github_url')}" if w.get("github_url") else "")
              + (f" · 파일 {len(w.get('files') or [])}개" if w.get("files") else ""))
    return 0


def cmd_status(args):
    status, data = request_json(args.url, "/api/status", {"id": args.id, "status": args.status})
    if status == 200 and data.get("ok"):
        print(f"✓ {args.id} → {args.status}")
        return 0
    print("오류:", data.get("error") or f"HTTP {status}", file=sys.stderr)
    return 1


def cmd_submit(args):
    if not args.consent:
        print("제출하려면 개인정보 수집·이용 동의가 필요합니다: --consent", file=sys.stderr)
        return 1
    files = []
    for path in args.file or []:
        p = Path(path)
        if not p.exists():
            print(f"파일이 없습니다: {path}", file=sys.stderr)
            return 1
        if p.stat().st_size > MAX_FILE:
            print(f"파일이 너무 큽니다(25MB): {path}", file=sys.stderr)
            return 1
        files.append({
            "name": p.name,
            "content_base64": base64.b64encode(p.read_bytes()).decode("ascii"),
        })
    if not files and not args.github and args.kind == "program":
        print("자동화 프로그램은 파일(--file) 또는 GitHub 주소(--github) 중 하나가 필요합니다.", file=sys.stderr)
        return 1
    payload = {
        "name": args.name,
        "contact": args.contact,
        "title": args.title,
        "description": args.desc or "",
        "github_url": args.github or "",
        "video_url": args.video or "",
        "files": files,
        "consent": True,
        "agent": "cli",
        "kind": args.kind,
    }
    status, data = request_json(args.url, "/api/submit", payload)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif status == 200 and data.get("ok"):
        print(f"✓ {data.get('message')}  (id: {data.get('id')})")
    else:
        print("제출 실패:", " / ".join(data.get("errors") or [data.get("error") or f"HTTP {status}"]), file=sys.stderr)
    return 0 if status == 200 and data.get("ok") else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="showcase", description="자동화 쇼케이스 CLI (로그인 불필요)")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"사이트 주소 (기본: {DEFAULT_URL}, 환경변수 SHOWCASE_URL)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("health", help="서버 상태 확인")
    p.set_defaults(func=cmd_health)

    p = sub.add_parser("list", help="제출된 작품 목록")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("submit", help="보고/작품 제출")
    p.add_argument("--name", required=True, help="이름 (최대 50자)")
    p.add_argument("--contact", required=True, help="연락처(이메일)")
    p.add_argument("--title", required=True, help="보고/작품 이름")
    p.add_argument("--kind", default="presentation", choices=["presentation", "todo", "program"], help="유형: presentation(발표자료) / todo(할 일) / program(자동화)")
    p.add_argument("--desc", default="", help="설명")
    p.add_argument("--github", default="", help="GitHub 주소 (https://github.com/사용자/저장소)")
    p.add_argument("--video", default="", help="데모 영상 링크")
    p.add_argument("--file", action="append", default=[], help="업로드할 파일 (여러 번 지정 가능)")
    p.add_argument("--consent", action="store_true", help="개인정보 수집·이용 동의 (필수)")
    p.add_argument("--json", action="store_true", help="JSON으로 결과 출력")
    p.set_defaults(func=cmd_submit)

    p = sub.add_parser("status", help="할 일/발표자료 상태 변경")
    p.add_argument("id", help="보고 id")
    p.add_argument("status", choices=["open", "done"], help="open(미완료) / done(완료)")
    p.set_defaults(func=cmd_status)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

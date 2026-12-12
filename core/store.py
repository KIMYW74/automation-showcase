# -*- coding: utf-8 -*-
"""자동화 쇼케이스 공용 로직.

- 저장소: SUPABASE_URL + SUPABASE_SERVICE_KEY 가 있으면 Supabase(REST/Storage),
  없으면 로컬(showcase/data/submissions)에 저장합니다.
- 외부 라이브러리 없이 표준 라이브러리만 사용합니다.
"""
import base64
import binascii
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_SUBMISSIONS = ROOT / "data" / "submissions"

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_BYTES = 60 * 1024 * 1024
MAX_FILES = 10

ALLOWED_EXTS = {
    ".py", ".js", ".ts", ".ipynb", ".json", ".txt", ".md",
    ".zip", ".tar", ".gz", ".7z",
    ".mp4", ".mov", ".webm", ".mkv", ".gif",
    ".png", ".jpg", ".jpeg", ".pdf",
    ".hwp", ".hwpx", ".docx", ".xlsx", ".pptx", ".csv",
}


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def supabase_config():
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ.get("SUPABASE_KEY") or ""
    return url, key


def storage_mode():
    url, key = supabase_config()
    return "supabase" if (url and key) else "local"


# ---------- Supabase REST ----------

def sb_request(method, path, body=None, headers=None):
    url, key = supabase_config()
    if not (url and key):
        raise RuntimeError("Supabase가 설정되지 않았습니다. (SUPABASE_URL / SUPABASE_SERVICE_KEY)")
    data = body if isinstance(body, (bytes, bytearray)) else (json.dumps(body).encode("utf-8") if body is not None else None)
    h = {"apikey": key, "Authorization": f"Bearer {key}", **(headers or {})}
    if body is not None and not isinstance(body, (bytes, bytearray)) and "Content-Type" not in h:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {"raw": raw}
        return e.code, payload


def storage_upload(submission_id, fname, raw):
    url, _ = supabase_config()
    path = f"/storage/v1/object/submissions/{submission_id}/{urllib.parse.quote(fname)}"
    req = urllib.request.Request(
        url + path, data=raw, method="POST",
        headers={
            "apikey": supabase_config()[1],
            "Authorization": f"Bearer {supabase_config()[1]}",
            "Content-Type": "application/octet-stream",
            "x-upsert": "false",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status in (200, 201)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Storage 업로드 실패({e.code}): {detail}")
    except Exception as e:
        raise RuntimeError(f"Storage 업로드 실패: {e}")


# ---------- 검증 ----------

def safe_name(name):
    name = os.path.basename(str(name or "file")).strip()
    name = re.sub(r"[^0-9A-Za-z._가-힣-]+", "_", name).strip("._")
    return name[:120] or "file"


def validate(payload):
    """(meta, files, errors) 반환. files = [(fname, bytes)]"""
    errors = []
    name = str(payload.get("name") or "").strip()
    contact = str(payload.get("contact") or "").strip()
    title = str(payload.get("title") or "").strip()
    description = str(payload.get("description") or "").strip()
    github_url = str(payload.get("github_url") or "").strip()
    video_url = str(payload.get("video_url") or "").strip()
    kind = str(payload.get("kind") or "presentation").strip().lower()
    consent = payload.get("consent") is True

    if kind not in ("presentation", "todo", "program"):
        errors.append("보고 유형은 presentation(발표자료) / todo(할 일) / program(자동화) 중 하나여야 합니다.")
    if not name or len(name) > 50:
        errors.append("이름은 1~50자로 입력하세요.")
    if not contact or len(contact) > 120:
        errors.append("연락처(이메일 등)를 입력하세요.")
    if not title or len(title) > 100:
        errors.append("작품 이름은 1~100자로 입력하세요.")
    if len(description) > 2000:
        errors.append("설명은 2000자 이내로 입력하세요.")
    if github_url and not re.match(r"^https://github\.com/[\w.-]+/[\w.-]+/?$", github_url):
        errors.append("GitHub 주소는 https://github.com/사용자/저장소 형식이어야 합니다.")
    if video_url and not re.match(r"^https?://", video_url):
        errors.append("데모 영상 링크는 http(s):// 주소여야 합니다.")
    if not consent:
        errors.append("개인정보 수집·이용에 동의해야 제출할 수 있습니다.")

    files_meta, decoded, total = [], [], 0
    raw_files = payload.get("files") or []
    if not isinstance(raw_files, list):
        errors.append("files는 배열이어야 합니다.")
        raw_files = []
    if len(raw_files) > MAX_FILES:
        errors.append(f"파일은 최대 {MAX_FILES}개까지 가능합니다.")
    for item in raw_files:
        if not isinstance(item, dict):
            errors.append("파일 항목 형식이 올바르지 않습니다.")
            continue
        fname = safe_name(item.get("name"))
        ext = Path(fname).suffix.lower()
        if ext not in ALLOWED_EXTS:
            errors.append(f"허용되지 않는 파일 형식입니다: {fname} ({ext or '확장자 없음'})")
            continue
        try:
            raw = base64.b64decode(str(item.get("content_base64") or ""), validate=True)
        except (binascii.Error, ValueError):
            errors.append(f"파일 내용을 읽을 수 없습니다: {fname}")
            continue
        if not raw:
            errors.append(f"빈 파일입니다: {fname}")
            continue
        if len(raw) > MAX_FILE_BYTES:
            errors.append(f"파일이 너무 큽니다(최대 25MB): {fname}")
            continue
        total += len(raw)
        if total > MAX_TOTAL_BYTES:
            errors.append("전체 첨부 용량이 60MB를 넘습니다.")
            break
        decoded.append((fname, raw))
        files_meta.append({"name": fname, "size": len(raw), "ext": ext})

    if not decoded and not github_url and kind == "program":
        errors.append("자동화 프로그램 파일을 올리거나 GitHub 주소를 입력하세요.")

    if errors:
        return None, None, errors

    meta = {
        "id": datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(2),
        "created_at": now_iso(),
        "name": name,
        "contact": contact,  # 개인정보 - 공개 목록에는 표시하지 않음
        "title": title,
        "description": description,
        "github_url": github_url,
        "video_url": video_url,
        "files": files_meta,
        "consent": True,
        "consent_at": now_iso(),
        "via": str(payload.get("agent") or "")[:80],
        "kind": kind,
        "status": "open",
    }
    return meta, decoded, []


# ---------- 저장/조회 ----------

def save_submission(meta, files):
    if storage_mode() == "supabase":
        for fname, raw in files:
            storage_upload(meta["id"], fname, raw)
        row = {k: meta[k] for k in ("id", "created_at", "name", "contact", "title", "description",
                                   "github_url", "video_url", "files", "consent", "consent_at", "via",
                                   "kind", "status")}
        status, data = sb_request("POST", "/rest/v1/submissions", row, {"Prefer": "return=minimal"})
        if status not in (200, 201, 204):
            raise RuntimeError(f"Supabase 저장 실패({status}): {str(data)[:300]}")
        return

    folder = LOCAL_SUBMISSIONS / meta["id"]
    folder.mkdir(parents=True, exist_ok=False)
    for fname, raw in files:
        (folder / fname).write_bytes(raw)
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def public_submission(meta):
    """개인정보(연락처)는 공개하지 않습니다."""
    return {
        "id": meta.get("id", ""),
        "created_at": meta.get("created_at", ""),
        "name": meta.get("name", ""),
        "title": meta.get("title", ""),
        "description": meta.get("description", ""),
        "github_url": meta.get("github_url", ""),
        "video_url": meta.get("video_url", ""),
        "files": [f.get("name", "") for f in (meta.get("files") or [])],
        "kind": meta.get("kind", "presentation"),
        "status": meta.get("status", "open"),
    }


def list_submissions():
    if storage_mode() == "supabase":
        status, data = sb_request("GET", "/rest/v1/public_submissions?select=*&order=created_at.desc&limit=200")
        if status != 200:
            raise RuntimeError(f"Supabase 조회 실패({status}): {str(data)[:300]}")
        return [public_submission(x) for x in (data or [])]
    items = []
    if LOCAL_SUBMISSIONS.exists():
        for meta_path in LOCAL_SUBMISSIONS.glob("*/meta.json"):
            try:
                items.append(json.loads(meta_path.read_text(encoding="utf-8")))
            except Exception:
                continue
    items.sort(key=lambda m: m.get("created_at", ""), reverse=True)
    return [public_submission(m) for m in items]


def handle_submit(payload):
    meta, files, errors = validate(payload)
    if errors:
        return 400, {"ok": False, "errors": errors}
    try:
        save_submission(meta, files)
    except Exception as e:
        return 500, {"ok": False, "error": str(e)}
    return 200, {
        "ok": True,
        "id": meta["id"],
        "message": f"제출 완료: {meta['title']} ({len(files)}개 파일)",
        "submission": public_submission(meta),
    }


def handle_list():
    try:
        items = list_submissions()
    except Exception as e:
        return 500, {"ok": False, "error": str(e)}
    return 200, {"ok": True, "count": len(items), "submissions": items}


def handle_status(payload):
    """할 일/발표자료 상태 변경: open <-> done."""
    sid = str(payload.get("id") or "").strip()
    status = str(payload.get("status") or "").strip().lower()
    if status not in ("open", "done"):
        return 400, {"ok": False, "error": "status는 open 또는 done 이어야 합니다."}
    if not re.match(r"^[0-9A-Za-z_]{4,64}$", sid):
        return 400, {"ok": False, "error": "id가 필요합니다."}
    if storage_mode() == "supabase":
        code, data = sb_request(
            "PATCH",
            f"/rest/v1/submissions?id=eq.{urllib.parse.quote(sid)}",
            {"status": status},
            {"Prefer": "return=representation"},
        )
        if code not in (200, 204):
            return 500, {"ok": False, "error": f"Supabase 갱신 실패({code}): {str(data)[:200]}"}
        return 200, {"ok": True, "id": sid, "status": status}
    meta_path = LOCAL_SUBMISSIONS / sid / "meta.json"
    if not meta_path.exists():
        return 404, {"ok": False, "error": "해당 보고를 찾을 수 없습니다."}
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["status"] = status
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return 200, {"ok": True, "id": sid, "status": status, "submission": public_submission(meta)}


def handle_health():
    return 200, {"ok": True, "service": "busan-automation-showcase", "storage": storage_mode(), "time": now_iso()}

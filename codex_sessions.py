# -*- coding: utf-8 -*-
"""Codex 会话清单：独立于 Cursor，只动 ~/.codex。"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.I,
)


def strip_ext_path(raw: str) -> str:
    s = (raw or "").strip()
    if s.startswith("\\\\?\\"):
        s = s[4:]
    elif s.startswith("//?/") or s.startswith("\\\\?/"):
        s = s[4:]
    return s


def fmt_size(n: int) -> str:
    if n <= 0:
        return "-"
    units = ["B", "KB", "MB", "GB"]
    v = float(n)
    for u in units:
        if v < 1024 or u == units[-1]:
            if u == "B":
                return f"{int(v)} {u}"
            return f"{v:.1f} {u}"
        v /= 1024
    return f"{n} B"


def fmt_ts_any(value: Any) -> str:
    if value is None or value == "" or value == 0:
        return "-"
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
        except (OSError, ValueError, OverflowError):
            return str(value)
    text = str(value).strip()
    if not text:
        return "-"
    try:
        iso = text.replace("Z", "+00:00")
        # 允许 7 位小数
        if "." in iso:
            head, rest = iso.split(".", 1)
            frac = rest.split("+", 1)[0].split("-", 1)[0]
            tz = rest[len(frac) :]
            iso = f"{head}.{frac[:6]}{tz}"
        return datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return text[:16]


def _text_from_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for c in content:
            if isinstance(c, dict):
                parts.append(
                    str(
                        c.get("text")
                        or c.get("input_text")
                        or c.get("content")
                        or ""
                    )
                )
            elif isinstance(c, str):
                parts.append(c)
        return "\n".join(p for p in parts if p)
    return ""


def parse_rollout_meta(path: Path) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    if not path.is_file():
        return meta
    try:
        with path.open(encoding="utf-8", errors="ignore") as f:
            for i, line in enumerate(f):
                if i > 80:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                kind = obj.get("type")
                payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
                if kind == "session_meta" and not meta.get("session_id"):
                    meta["session_id"] = str(
                        payload.get("id") or payload.get("session_id") or ""
                    )
                    meta["cwd"] = strip_ext_path(str(payload.get("cwd") or ""))
                    meta["source"] = str(
                        payload.get("originator")
                        or payload.get("source")
                        or payload.get("thread_source")
                        or ""
                    )
                    meta["created"] = payload.get("timestamp") or obj.get("timestamp")
                    if payload.get("cli_version"):
                        meta["cli_version"] = str(payload.get("cli_version"))
                if meta.get("preview"):
                    continue
                role = ""
                text = ""
                if kind == "response_item" and payload.get("type") == "message":
                    role = str(payload.get("role") or "")
                    text = _text_from_content(payload.get("content"))
                elif kind == "event_msg" and payload.get("type") in {
                    "user_message",
                    "user_input",
                }:
                    role = "user"
                    text = _text_from_content(
                        payload.get("content") or payload.get("message") or payload.get("text")
                    )
                if role == "user" and text.strip():
                    preview = re.sub(r"\s+", " ", text).strip()[:80]
                    meta["preview"] = preview
                    if not meta.get("title") and not preview.startswith("<"):
                        meta["title"] = preview[:48]
    except OSError:
        return meta
    return meta


def session_id_from_name(name: str) -> str:
    hits = UUID_RE.findall(name or "")
    return hits[-1].lower() if hits else ""


@dataclass
class CodexSession:
    session_id: str
    title: str
    cwd: str
    source: str
    created_at: int
    updated_at: int
    rollout_path: str
    size_bytes: int
    status: str  # active | archived | missing
    in_index: bool = False
    in_sqlite: bool = False
    preview: str = ""


class CodexSessionStore:
    def __init__(self, codex_home: Path):
        self.home = Path(codex_home)
        self.sessions_dir = self.home / "sessions"
        self.archived_dir = self.home / "archived_sessions"
        self.index_path = self.home / "session_index.jsonl"

    def ok(self) -> bool:
        return self.home.is_dir()

    def _find_db(self, prefix: str) -> Path | None:
        cands = sorted(
            self.home.glob(f"{prefix}_*.sqlite"),
            key=lambda p: p.stat().st_mtime if p.is_file() else 0,
            reverse=True,
        )
        return cands[0] if cands else None

    def _connect(self, path: Path, *, readonly: bool = False) -> sqlite3.Connection:
        if readonly:
            uri = path.resolve().as_uri() + "?mode=ro"
            con = sqlite3.connect(uri, uri=True, timeout=30)
        else:
            con = sqlite3.connect(str(path), timeout=30)
        con.execute("PRAGMA busy_timeout=30000")
        return con

    def _index_map(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        if not self.index_path.is_file():
            return out
        try:
            with self.index_path.open(encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(obj, dict):
                        continue
                    sid = str(obj.get("id") or "").strip().lower()
                    if sid:
                        out[sid] = obj
        except OSError:
            return out
        return out

    def _sqlite_threads(self) -> list[dict[str, Any]]:
        db = self._find_db("state")
        if not db:
            return []
        try:
            con = self._connect(db, readonly=True)
            try:
                rows = con.execute(
                    "SELECT id, title, cwd, source, created_at, updated_at, "
                    "tokens_used, rollout_path FROM threads"
                ).fetchall()
            finally:
                con.close()
        except sqlite3.Error:
            return []
        out: list[dict[str, Any]] = []
        for row in rows:
            out.append(
                {
                    "id": str(row[0] or "").lower(),
                    "title": str(row[1] or "").strip(),
                    "cwd": strip_ext_path(str(row[2] or "")),
                    "source": str(row[3] or ""),
                    "created_at": int(row[4] or 0),
                    "updated_at": int(row[5] or 0),
                    "tokens_used": int(row[6] or 0),
                    "rollout_path": strip_ext_path(str(row[7] or "")),
                }
            )
        return out

    def _scan_rollouts(self) -> dict[str, dict[str, Any]]:
        found: dict[str, dict[str, Any]] = {}
        for root, status in (
            (self.sessions_dir, "active"),
            (self.archived_dir, "archived"),
        ):
            if not root.is_dir():
                continue
            for p in root.rglob("*.jsonl"):
                sid = session_id_from_name(p.name)
                if not sid:
                    continue
                try:
                    st = p.stat()
                    size = int(st.st_size)
                    mtime = int(st.st_mtime)
                except OSError:
                    size = 0
                    mtime = 0
                found[sid] = {
                    "path": str(p),
                    "status": status,
                    "size": size,
                    "mtime": mtime,
                }
        return found

    def list_sessions(self) -> list[CodexSession]:
        index = self._index_map()
        files = self._scan_rollouts()
        threads = self._sqlite_threads()
        by_id: dict[str, CodexSession] = {}

        def upsert(
            sid: str,
            *,
            title: str = "",
            cwd: str = "",
            source: str = "",
            created_at: int = 0,
            updated_at: int = 0,
            rollout_path: str = "",
            size_bytes: int = 0,
            status: str = "",
            in_index: bool = False,
            in_sqlite: bool = False,
            preview: str = "",
            prefer_title: bool = False,
        ) -> None:
            if not sid:
                return
            rec = by_id.get(sid)
            if not rec:
                rec = CodexSession(
                    session_id=sid,
                    title=title or "(untitled)",
                    cwd=cwd,
                    source=source,
                    created_at=created_at,
                    updated_at=updated_at,
                    rollout_path=rollout_path,
                    size_bytes=size_bytes,
                    status=status or "missing",
                    in_index=in_index,
                    in_sqlite=in_sqlite,
                    preview=preview,
                )
                by_id[sid] = rec
                return
            if title and (
                rec.title in {"", "(untitled)"}
                or prefer_title
                or rec.title.startswith("<")
            ):
                rec.title = title
            if cwd and not rec.cwd:
                rec.cwd = cwd
            if source and not rec.source:
                rec.source = source
            if created_at and (not rec.created_at or created_at < rec.created_at):
                rec.created_at = created_at
            if updated_at and updated_at > rec.updated_at:
                rec.updated_at = updated_at
            if rollout_path and (not rec.rollout_path or Path(rollout_path).is_file()):
                rec.rollout_path = rollout_path
            if size_bytes:
                rec.size_bytes = size_bytes
            if status:
                rec.status = status
            rec.in_index = rec.in_index or in_index
            rec.in_sqlite = rec.in_sqlite or in_sqlite
            if preview and not rec.preview:
                rec.preview = preview

        for row in threads:
            sid = row["id"]
            rpath = row["rollout_path"]
            exists = bool(rpath and Path(rpath).is_file())
            archived = "archived_sessions" in rpath.replace("\\", "/").lower()
            if exists:
                status = "archived" if archived else "active"
                try:
                    size = Path(rpath).stat().st_size
                except OSError:
                    size = 0
            else:
                status = "missing"
                size = 0
            upsert(
                sid,
                title=row["title"],
                cwd=row["cwd"],
                source=row["source"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                rollout_path=rpath,
                size_bytes=size,
                status=status,
                in_sqlite=True,
                prefer_title=True,
            )

        for sid, obj in index.items():
            updated = obj.get("updated_at")
            ts = 0
            if isinstance(updated, (int, float)):
                ts = int(updated)
            elif isinstance(updated, str):
                try:
                    iso = updated.replace("Z", "+00:00")
                    ts = int(datetime.fromisoformat(iso).timestamp())
                except ValueError:
                    ts = 0
            upsert(
                sid,
                title=str(obj.get("thread_name") or "").strip(),
                updated_at=ts,
                in_index=True,
                prefer_title=True,
            )

        for sid, info in files.items():
            meta = parse_rollout_meta(Path(info["path"]))
            created = 0
            raw_created = meta.get("created")
            if isinstance(raw_created, str):
                try:
                    created = int(
                        datetime.fromisoformat(
                            raw_created.replace("Z", "+00:00")
                        ).timestamp()
                    )
                except ValueError:
                    created = 0
            upsert(
                sid,
                title=str(meta.get("title") or "").strip(),
                cwd=str(meta.get("cwd") or ""),
                source=str(meta.get("source") or ""),
                created_at=created,
                updated_at=int(info.get("mtime") or 0),
                rollout_path=info["path"],
                size_bytes=int(info.get("size") or 0),
                status=str(info.get("status") or "active"),
                preview=str(meta.get("preview") or ""),
            )

        out = list(by_id.values())
        out.sort(key=lambda r: r.updated_at or r.created_at, reverse=True)
        return out

    def _rewrite_index(self, drop_ids: set[str]) -> None:
        if not self.index_path.is_file() or not drop_ids:
            return
        keep: list[str] = []
        with self.index_path.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                raw = line.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                    sid = str(obj.get("id") or "").lower()
                    if sid in drop_ids:
                        continue
                except json.JSONDecodeError:
                    pass
                keep.append(raw)
        tmp = self.index_path.with_suffix(".jsonl.tmp")
        tmp.write_text(
            ("".join(x + "\n" for x in keep)),
            encoding="utf-8",
        )
        tmp.replace(self.index_path)

    def _update_sqlite_path(self, sid: str, new_path: str) -> None:
        db = self._find_db("state")
        if not db:
            return
        con = self._connect(db)
        try:
            con.execute(
                "UPDATE threads SET rollout_path=?, updated_at=? WHERE lower(id)=?",
                (new_path, int(datetime.now().timestamp()), sid.lower()),
            )
            con.commit()
        finally:
            con.close()

    def _delete_sqlite_rows(self, sids: list[str]) -> None:
        ids = [s.lower() for s in sids if s]
        if not ids:
            return
        placeholders = ",".join("?" * len(ids))
        state = self._find_db("state")
        if state:
            con = self._connect(state)
            try:
                con.execute(
                    f"DELETE FROM thread_dynamic_tools WHERE lower(thread_id) IN ({placeholders})",
                    ids,
                )
                con.execute(
                    f"DELETE FROM thread_spawn_edges WHERE lower(parent_thread_id) IN ({placeholders}) "
                    f"OR lower(child_thread_id) IN ({placeholders})",
                    ids + ids,
                )
                try:
                    con.execute(
                        f"DELETE FROM thread_attachments WHERE lower(thread_id) IN ({placeholders})",
                        ids,
                    )
                except sqlite3.Error:
                    pass
                con.execute(
                    f"DELETE FROM threads WHERE lower(id) IN ({placeholders})",
                    ids,
                )
                con.commit()
            finally:
                con.close()
        hist = self._find_db("thread_history")
        if not hist:
            return
        con = self._connect(hist)
        try:
            for table in (
                "thread_turns",
                "thread_items",
                "thread_history_projection_state",
                "thread_realtime_items",
            ):
                try:
                    con.execute(
                        f"DELETE FROM {table} WHERE lower(thread_id) IN ({placeholders})",
                        ids,
                    )
                except sqlite3.Error:
                    pass
            con.commit()
        finally:
            con.close()

    def archive_many(self, sessions: list[CodexSession]) -> int:
        n = 0
        self.archived_dir.mkdir(parents=True, exist_ok=True)
        for rec in sessions:
            src = Path(rec.rollout_path) if rec.rollout_path else None
            if not src or not src.is_file():
                continue
            if "archived_sessions" in str(src).replace("\\", "/").lower():
                continue
            dest = self.archived_dir / src.name
            if dest.exists():
                dest = self.archived_dir / f"{src.stem}-dup{src.suffix}"
            shutil.move(str(src), str(dest))
            try:
                self._update_sqlite_path(rec.session_id, str(dest))
            except sqlite3.Error:
                pass
            n += 1
        return n

    def hard_delete_many(self, sessions: list[CodexSession]) -> int:
        ids = [s.session_id for s in sessions if s.session_id]
        for rec in sessions:
            src = Path(rec.rollout_path) if rec.rollout_path else None
            if src and src.is_file():
                try:
                    src.unlink()
                except OSError:
                    pass
        self._rewrite_index(set(ids))
        try:
            self._delete_sqlite_rows(ids)
        except sqlite3.Error:
            pass
        return len(ids)

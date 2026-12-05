# -*- coding: utf-8 -*-
"""Cursor / Codex 工作区身份清单 + 对话迁移/合并。"""
from __future__ import annotations

import json
import shutil
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cursor_workspace_store import path_to_file_uri, uri_to_path
from store import SyncStore


@dataclass
class WorkspaceIdentity:
    workspace_id: str
    kind: str  # folder | code-workspace | untitled | remote | empty | orphan
    display_name: str
    location: str  # human path / uri
    exists: bool = True
    chat_count: int = 0
    storage_dir: str = ""
    sources: list[str] = field(default_factory=list)
    sample_titles: list[str] = field(default_factory=list)
    identifier: dict[str, Any] = field(default_factory=dict)


def _uri_display(uri: str) -> str:
    if not uri:
        return ""
    if uri.startswith("file:"):
        return uri_to_path(uri) or uri
    return uri


def _kind_from_uri(uri: str) -> str:
    u = (uri or "").lower()
    if not u:
        return "orphan"
    if "workspaces/" in u.replace("\\", "/") and u.endswith("workspace.json"):
        return "untitled"
    if u.endswith(".code-workspace") or ".code-workspace" in u:
        return "code-workspace"
    if u.startswith("vscode-remote:") or u.startswith("ssh-remote"):
        return "remote"
    if "folder" in u or u.startswith("file:"):
        return "folder"
    return "folder"


def build_identifier_from_storage(
    workspace_id: str, storage_json: dict[str, Any]
) -> dict[str, Any]:
    """Build workspaceIdentifier blob matching Cursor's shapes."""
    folder = storage_json.get("folder")
    workspace = storage_json.get("workspace")
    if folder:
        path = uri_to_path(str(folder)) or str(folder)
        external = str(folder) if str(folder).startswith("file:") else path_to_file_uri(path)
        return {
            "id": workspace_id,
            "uri": {
                "$mid": 1,
                "fsPath": path,
                "external": external,
                "path": "/" + path.replace("\\", "/").lstrip("/"),
                "scheme": "file",
            },
        }
    if workspace:
        external = (
            str(workspace)
            if str(workspace).startswith("file:")
            else path_to_file_uri(str(workspace))
        )
        return {
            "id": workspace_id,
            "configPath": {
                "$mid": 1,
                "external": external,
                "path": "/"
                + (uri_to_path(str(workspace)) or str(workspace)).replace("\\", "/").lstrip(
                    "/"
                ),
                "scheme": "file",
            },
        }
    return {"id": workspace_id}


class CursorWorkspaceOps:
    def __init__(self, store: SyncStore):
        self.store = store
        self.user = store.cursor_user_data / "User"
        self.db_path = self.user / "globalStorage" / "state.vscdb"
        self.ws_root = self.user / "workspaceStorage"

    def list_identities(self) -> list[WorkspaceIdentity]:
        by_id: dict[str, WorkspaceIdentity] = {}

        def upsert(
            wid: str,
            *,
            kind: str = "",
            name: str = "",
            location: str = "",
            exists: bool = True,
            storage_dir: str = "",
            source: str = "",
            identifier: dict[str, Any] | None = None,
            chat_count: int | None = None,
            samples: list[str] | None = None,
        ) -> None:
            if not wid:
                return
            item = by_id.get(wid)
            if not item:
                item = WorkspaceIdentity(
                    workspace_id=wid,
                    kind=kind or "orphan",
                    display_name=name or wid[:12],
                    location=location or "",
                    exists=exists,
                    storage_dir=storage_dir,
                    identifier=identifier or {"id": wid},
                )
                by_id[wid] = item
            if kind and (item.kind in {"orphan", ""} or item.kind == "orphan"):
                item.kind = kind
            elif kind and item.kind == "orphan":
                item.kind = kind
            if name and (
                item.display_name in {"", wid, wid[:12]}
                or item.display_name == item.workspace_id[:12]
            ):
                item.display_name = name
            if location and not item.location:
                item.location = location
            if storage_dir and not item.storage_dir:
                item.storage_dir = storage_dir
            if identifier:
                item.identifier = identifier
            if source and source not in item.sources:
                item.sources.append(source)
            if chat_count is not None:
                item.chat_count = max(item.chat_count, chat_count)
            if samples:
                for t in samples:
                    if t and t not in item.sample_titles:
                        item.sample_titles.append(t)
                item.sample_titles = item.sample_titles[:3]
            if not exists:
                item.exists = False

        # 1) workspaceStorage dirs
        if self.ws_root.is_dir():
            for d in self.ws_root.iterdir():
                if not d.is_dir():
                    continue
                wj = d / "workspace.json"
                if not wj.is_file():
                    # empty-window style
                    upsert(
                        d.name,
                        kind="empty" if d.name.isdigit() or d.name == "empty-window" else "orphan",
                        name=f"(空窗口 {d.name[:8]})" if d.name.isdigit() else d.name,
                        location="(无 workspace.json)",
                        exists=True,
                        storage_dir=str(d),
                        source="workspaceStorage",
                    )
                    continue
                try:
                    data = json.loads(wj.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                uri = str(data.get("folder") or data.get("workspace") or "")
                loc = _uri_display(uri) if uri else "(unknown)"
                kind = "folder" if data.get("folder") else _kind_from_uri(uri)
                if data.get("workspace") and "Workspaces/" in uri.replace("\\", "/"):
                    kind = "untitled"
                elif data.get("workspace"):
                    kind = "code-workspace"
                if uri.startswith("vscode-remote:") or "://" in loc and not loc[1:2] == ":":
                    if not uri.startswith("file:"):
                        kind = "remote"
                name = Path(loc).name if loc and not loc.startswith("(") else kind
                if kind == "code-workspace":
                    name = Path(loc).stem or name
                if kind == "untitled":
                    name = "Untitled (Workspace)"
                exists = True
                if kind in {"folder", "code-workspace"} and loc and "://" not in loc:
                    exists = Path(loc).exists()
                ident = build_identifier_from_storage(d.name, data)
                upsert(
                    d.name,
                    kind=kind,
                    name=name,
                    location=loc,
                    exists=exists,
                    storage_dir=str(d),
                    source="workspaceStorage",
                    identifier=ident,
                )

        # 2) chat counts + samples from composerHeaders
        if self.db_path.is_file():
            try:
                uri = self.db_path.resolve().as_uri() + "?mode=ro"
                con = sqlite3.connect(uri, uri=True, timeout=30)
                try:
                    has_table = con.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='composerHeaders'"
                    ).fetchone()
                    if has_table:
                        rows = con.execute(
                            "SELECT workspaceId, COUNT(*) FROM composerHeaders "
                            "GROUP BY workspaceId"
                        ).fetchall()
                        for wid, cnt in rows:
                            wid_s = str(wid or "").strip() or "(null)"
                            upsert(
                                wid_s,
                                chat_count=int(cnt or 0),
                                source="composerHeaders",
                            )
                            # samples
                            samples = con.execute(
                                "SELECT json_extract(value,'$.name') FROM composerHeaders "
                                "WHERE workspaceId=? AND json_extract(value,'$.name') IS NOT NULL "
                                "AND length(json_extract(value,'$.name'))>0 "
                                "ORDER BY recency DESC LIMIT 3",
                                (wid,),
                            ).fetchall()
                            titles = [str(r[0]) for r in samples if r and r[0]]
                            if titles:
                                upsert(wid_s, samples=titles)
                            # kind hint for numeric / empty
                            if wid_s.isdigit():
                                upsert(wid_s, kind="untitled", name=f"Untitled#{wid_s[-6:]}")
                            elif wid_s == "empty-window":
                                upsert(
                                    wid_s,
                                    kind="empty",
                                    name="empty-window",
                                    location="(空窗口)",
                                )
                finally:
                    con.close()
            except sqlite3.Error:
                pass

        items = list(by_id.values())
        # prefer meaningful names from location
        for it in items:
            if it.location and not it.location.startswith("("):
                leaf = Path(it.location).name
                if leaf and it.display_name in {
                    it.workspace_id,
                    it.workspace_id[:12],
                    "folder",
                    "orphan",
                }:
                    it.display_name = leaf
        items.sort(
            key=lambda x: (
                0 if x.chat_count else 1,
                0 if x.exists else 1,
                -x.chat_count,
                x.display_name.lower(),
            )
        )
        return items

    def identity_label(self, it: WorkspaceIdentity) -> str:
        mark = {
            "folder": "文件夹",
            "code-workspace": "工作区文件",
            "untitled": "Untitled",
            "remote": "远程",
            "empty": "空窗口",
            "orphan": "孤儿",
        }.get(it.kind, it.kind)
        return f"[{mark}] {it.display_name} · {it.chat_count} 对话 · {it.location or it.workspace_id}"


def migrate_cursor_chats(
    store: SyncStore,
    composer_ids: list[str],
    *,
    target_workspace_id: str,
    target_identifier: dict[str, Any],
    also_composer_data: bool = True,
) -> dict[str, Any]:
    """Rebind selected chats onto another workspace identity (migrate / merge)."""
    ids = [c for c in dict.fromkeys(composer_ids) if c]
    result = {"ok": 0, "fail": 0, "ids": ids, "target": target_workspace_id}
    if not ids or not target_workspace_id:
        return result

    use_table = store.headers_use_table()
    if use_table:
        con = store._connect()
        try:
            for cid in ids:
                row = con.execute(
                    "SELECT value FROM composerHeaders WHERE composerId=?",
                    (cid,),
                ).fetchone()
                if not row:
                    result["fail"] += 1
                    continue
                val = row[0]
                obj: dict[str, Any] = {}
                if val:
                    text = val if isinstance(val, str) else val.decode("utf-8", "ignore")
                    try:
                        parsed = json.loads(text)
                        if isinstance(parsed, dict):
                            obj = parsed
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        obj = {}
                obj.setdefault("composerId", cid)
                obj["workspaceIdentifier"] = target_identifier
                con.execute(
                    "UPDATE composerHeaders SET workspaceId=?, value=? WHERE composerId=?",
                    (
                        target_workspace_id,
                        json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
                        cid,
                    ),
                )
                result["ok"] += 1
            con.commit()
        except sqlite3.Error:
            result["fail"] += len(ids) - result["ok"]
        finally:
            con.close()
    else:
        headers = store.get_db_json("composer.composerHeaders", {}) or {}
        composers = headers.get("allComposers") or []
        for e in composers:
            if not isinstance(e, dict):
                continue
            if str(e.get("composerId")) in ids:
                e["workspaceIdentifier"] = target_identifier
                result["ok"] += 1
        store.set_db_json("composer.composerHeaders", headers)
        result["fail"] = len(ids) - result["ok"]

    if also_composer_data:
        for cid in ids:
            data = store.get_composer_data(cid)
            if not isinstance(data, dict):
                continue
            data["workspaceIdentifier"] = target_identifier
            # persist via set name trick path — write composerData key
            try:
                key = f"composerData:{cid}"
                # cursorDiskKV preferred for large blobs
                con = store._connect()
                try:
                    # try ItemTable first then cursorDiskKV
                    row = con.execute(
                        "SELECT 1 FROM cursorDiskKV WHERE key=? LIMIT 1", (key,)
                    ).fetchone()
                    payload = json.dumps(data, ensure_ascii=False)
                    if row:
                        con.execute(
                            "UPDATE cursorDiskKV SET value=? WHERE key=?",
                            (payload, key),
                        )
                    else:
                        row2 = con.execute(
                            "SELECT 1 FROM ItemTable WHERE key=? LIMIT 1", (key,)
                        ).fetchone()
                        if row2:
                            con.execute(
                                "UPDATE ItemTable SET value=? WHERE key=?",
                                (payload, key),
                            )
                    con.commit()
                finally:
                    con.close()
            except (sqlite3.Error, TypeError, ValueError):
                pass

    # Ensure target workspaceStorage has selectedComposerIds union
    _merge_selected_into_target(store, target_workspace_id, ids)
    return result


def _merge_selected_into_target(
    store: SyncStore, target_workspace_id: str, composer_ids: list[str]
) -> None:
    ws_dir = store.cursor_user_data / "User" / "workspaceStorage" / target_workspace_id
    db = ws_dir / "state.vscdb"
    if not db.is_file():
        return
    try:
        con = sqlite3.connect(str(db), timeout=30)
        try:
            row = con.execute(
                "SELECT value FROM ItemTable WHERE key=?",
                ("composer.composerData",),
            ).fetchone()
            data: dict[str, Any]
            if row and row[0]:
                text = row[0] if isinstance(row[0], str) else row[0].decode("utf-8", "ignore")
                data = json.loads(text)
            else:
                data = {
                    "selectedComposerIds": [],
                    "lastFocusedComposerIds": [],
                    "hasMigratedComposerData": True,
                    "hasMigratedMultipleComposers": True,
                }
            selected = list(data.get("selectedComposerIds") or [])
            focused = list(data.get("lastFocusedComposerIds") or [])
            for cid in composer_ids:
                if cid not in selected:
                    selected.append(cid)
                if cid not in focused:
                    focused.append(cid)
            data["selectedComposerIds"] = selected
            data["lastFocusedComposerIds"] = focused
            con.execute(
                "INSERT OR REPLACE INTO ItemTable(key, value) VALUES (?, ?)",
                ("composer.composerData", json.dumps(data, ensure_ascii=False)),
            )
            con.commit()
        finally:
            con.close()
    except (sqlite3.Error, json.JSONDecodeError, UnicodeDecodeError, OSError):
        return


# ----- Codex project (cwd) ops -----


@dataclass
class CodexProject:
    cwd: str
    session_count: int
    active: int
    archived: int
    missing: int
    sample_titles: list[str] = field(default_factory=list)
    exists: bool = True


def list_codex_projects(sessions: list[Any]) -> list[CodexProject]:
    by: dict[str, CodexProject] = {}
    for s in sessions:
        cwd = (getattr(s, "cwd", None) or "").strip() or "(未绑定 cwd)"
        p = by.get(cwd)
        if not p:
            exists = True
            if cwd.startswith("("):
                exists = False
            else:
                try:
                    exists = Path(cwd).exists()
                except OSError:
                    exists = False
            p = CodexProject(cwd=cwd, session_count=0, active=0, archived=0, missing=0, exists=exists)
            by[cwd] = p
        p.session_count += 1
        st = getattr(s, "status", "") or ""
        if st == "active":
            p.active += 1
        elif st == "archived":
            p.archived += 1
        else:
            p.missing += 1
        title = (getattr(s, "title", None) or "").strip()
        if title and title not in p.sample_titles and title != "(untitled)":
            p.sample_titles.append(title[:48])
            p.sample_titles = p.sample_titles[:3]
    items = list(by.values())
    items.sort(key=lambda x: (-x.session_count, x.cwd.lower()))
    return items


def rebind_codex_session_cwd(
    session: Any,
    new_cwd: str,
    *,
    codex_home: Path,
) -> bool:
    """Rewrite cwd in rollout jsonl session_meta + sqlite threads row."""
    new_cwd = str(Path(new_cwd)).strip() if new_cwd and not new_cwd.startswith("(") else new_cwd
    rpath = Path(getattr(session, "rollout_path", "") or "")
    sid = str(getattr(session, "session_id", "") or "").lower()
    ok = False
    if rpath.is_file():
        try:
            lines = rpath.read_text(encoding="utf-8", errors="ignore").splitlines()
            out_lines: list[str] = []
            changed = False
            for line in lines:
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    out_lines.append(line)
                    continue
                if (
                    isinstance(obj, dict)
                    and obj.get("type") == "session_meta"
                    and isinstance(obj.get("payload"), dict)
                ):
                    obj["payload"]["cwd"] = new_cwd
                    changed = True
                    out_lines.append(json.dumps(obj, ensure_ascii=False))
                else:
                    out_lines.append(line)
            if changed:
                bak = rpath.with_suffix(rpath.suffix + ".bak_cwd")
                if not bak.exists():
                    shutil.copy2(rpath, bak)
                rpath.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
                ok = True
        except OSError:
            pass

    # sqlite threads
    home = Path(codex_home)
    dbs = sorted(home.glob("state_*.sqlite"), key=lambda p: p.stat().st_mtime, reverse=True)
    for db in dbs[:1]:
        try:
            con = sqlite3.connect(str(db), timeout=30)
            try:
                cur = con.execute(
                    "UPDATE threads SET cwd=? WHERE lower(id)=?",
                    (new_cwd, sid),
                )
                con.commit()
                if cur.rowcount:
                    ok = True
            finally:
                con.close()
        except sqlite3.Error:
            continue
    return ok

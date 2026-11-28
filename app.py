# -*- coding: utf-8 -*-
"""Cursor / Codex 分台管理器."""
from __future__ import annotations

import csv
import io
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from backup import BACKUP_ROOT, backup_codex_sessions, backup_workspace_paths, list_recent_backups
from chats import ChatInventory, fmt_ts
from codex_sessions import CodexSessionStore, fmt_size, fmt_ts_any
from cursor_workspace_store import CursorStore
from store import (
    SyncStore,
    codex_process_running,
    detect_user_data,
    ensure_data_dir,
    process_running,
)
from ui_theme import THEMES, inject_i18n, inject_theme

st.set_page_config(
    page_title="Cursor / Codex 管理器",
    page_icon="◇",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "product" not in st.session_state:
    qp = st.query_params.get("app", "cursor")
    st.session_state.product = "codex" if str(qp).lower() == "codex" else "cursor"

product = st.session_state.product
inject_theme(product)
inject_i18n()

ensure_data_dir()
store = SyncStore()
inv = ChatInventory(store)
ws_store = CursorStore(Path(detect_user_data()))
cx_store = CodexSessionStore(store.codex_home)


def _bust_caches() -> None:
    st.session_state.pop("cache_ws_items", None)
    st.session_state.pop("cache_chat_light", None)
    st.session_state.pop("cache_codex_sessions", None)
    st.session_state.pop("title_records", None)


def load_workspaces(*, force: bool = False):
    if force or "cache_ws_items" not in st.session_state:
        st.session_state.cache_ws_items = ws_store.list_workspaces()
    return st.session_state.cache_ws_items


def load_chats_light(*, force: bool = False):
    if force or "cache_chat_light" not in st.session_state:
        st.session_state.cache_chat_light = inv.list_chats(light=True)
    return st.session_state.cache_chat_light


def load_codex_sessions(*, force: bool = False):
    if force or "cache_codex_sessions" not in st.session_state:
        st.session_state.cache_codex_sessions = cx_store.list_sessions()
    return st.session_state.cache_codex_sessions


def header_id_set() -> set[str]:
    return {
        str(e.get("composerId"))
        for e in inv.store.list_composer_header_entries()
        if isinstance(e, dict) and e.get("composerId")
    }


def workspace_label(r) -> str:
    wp = (r.workspace_path or "").strip()
    if wp:
        return str(Path(wp)).replace("/", "\\") if not wp.startswith("(") else wp
    if r.project_slug:
        return f"(slug) {r.project_slug}"
    return "(未绑定 · 无路径)"


def process_status_cached(ttl_sec: float = 20.0) -> tuple[bool, bool]:
    now = time.time()
    cache = st.session_state.get("_proc_status")
    if cache and now - cache[0] < ttl_sec:
        return cache[1], cache[2]
    c_run = process_running("Cursor.exe")
    x_run = codex_process_running()
    st.session_state["_proc_status"] = (now, c_run, x_run)
    return c_run, x_run


def write_guard(target: str, widget_key: str) -> bool:
    """target: cursor | codex"""
    c_run, x_run = process_status_cached()
    running = c_run if target == "cursor" else x_run
    name = "Cursor" if target == "cursor" else "Codex"
    if not running:
        return True
    st.warning(f"{name} 正在运行：写入可能被内存覆盖。建议先完全退出 {name}。")
    return st.checkbox("仍要写入（我已知晓风险）", value=False, key=widget_key)


# ---------- shell ----------
c_run, x_run = process_status_cached()
theme = THEMES[product]

if product == "cursor":
    hint = "只动 Cursor 用户数据：工作区缓存、对话归档/硬删、补标题。不碰 Codex 会话。"
    active_path_label = "用户数据"
    active_path = store.cursor_user_data
    pills = [
        f'<span class="status-pill {"pill-on" if c_run else "pill-off"}">Cursor {"运行中" if c_run else "未开"}</span>',
        f'<span class="status-pill {"pill-on" if x_run else "pill-off"}">Codex {"运行中" if x_run else "未开"}</span>',
    ]
    if store.headers_use_table():
        pills.append('<span class="status-pill pill-on">对话列表：新表</span>')
else:
    hint = "只动 ~/.codex：会话归档/硬删、Keep-in-sync、MCP。不碰 Cursor 对话库。"
    active_path_label = "Codex 主目录"
    active_path = store.codex_home
    pills = [
        f'<span class="status-pill {"pill-on" if x_run else "pill-off"}">Codex {"运行中" if x_run else "未开"}</span>',
        f'<span class="status-pill {"pill-on" if c_run else "pill-off"}">Cursor {"运行中" if c_run else "未开"}</span>',
    ]
    if store.ok():
        pills.append('<span class="status-pill pill-on">全局状态：可读</span>')

brand_word = "Cursor" if product == "cursor" else "Codex"
st.markdown(
    f"""
<div class="hero-shell">
  <div class="hero-top">
    <div class="hero-copy">
      <div class="brand-kicker">◇ Dual Agent Desk</div>
      <p class="brand-title">{brand_word} <span>工作台</span></p>
      <p class="hint" style="margin:0">{hint}</p>
    </div>
    <div class="hero-status">{"".join(pills)}</div>
  </div>
  <div class="hero-path">{active_path_label}<br><code>{active_path}</code></div>
</div>
""",
    unsafe_allow_html=True,
)

picked = st.radio(
    "工作台",
    options=["cursor", "codex"],
    format_func=lambda x: "Cursor 工作台" if x == "cursor" else "Codex 工作台",
    horizontal=True,
    key="product",
    label_visibility="collapsed",
)
if str(st.query_params.get("app", "")) != picked:
    st.query_params["app"] = picked

st.markdown(
    f'<p class="split-note">{theme["sub"]} · 两边数据隔离，操作不会串台 · 左侧可同时查看两边路径</p>',
    unsafe_allow_html=True,
)

if product == "cursor" and not store.cursor_db_ok():
    st.error(f"找不到 Cursor 数据库：`{store.db_path}`")
    st.stop()
if product == "codex" and not cx_store.ok():
    st.error(f"找不到 Codex 主目录：`{store.codex_home}`")
    st.stop()


def _path_card(name: str, rows: list[tuple[str, object]], *, active: bool) -> str:
    badge = '<span class="path-badge">当前</span>' if active else ""
    body = "".join(
        f'<div class="path-row"><strong>{label}</strong><code>{value}</code></div>'
        for label, value in rows
    )
    cls = "path-card active" if active else "path-card"
    return f'<div class="{cls}"><div class="path-label">{name}{badge}</div>{body}</div>'


with st.sidebar:
    st.markdown("### 路径总览")
    st.caption("两边路径始终可见；高亮的是当前工作台。")
    st.markdown(
        _path_card(
            "Cursor",
            [
                ("主目录", store.cursor_home),
                ("用户数据", store.cursor_user_data),
                ("数据库", store.db_path),
            ],
            active=product == "cursor",
        ),
        unsafe_allow_html=True,
    )
    st.markdown(
        _path_card(
            "Codex",
            [
                ("主目录", store.codex_home),
                ("全局状态", store.global_state_path),
                ("配置", store.config_toml),
            ],
            active=product == "codex",
        ),
        unsafe_allow_html=True,
    )
    st.markdown("### 备份")
    st.caption(f"目录：`{BACKUP_ROOT}`")
    recent = list_recent_backups(8)
    reason_cn = {
        "archive": "归档",
        "hard-delete": "硬删除",
        "workspace-remove": "清工作区",
        "workspace-hard-remove": "硬清工作区",
        "smoke-test": "测试",
        "codex-archive": "Codex 归档",
        "codex-hard-delete": "Codex 硬删",
    }
    shown = 0
    for b in recent:
        reason = str(b.get("reason") or "")
        if product == "codex" and not reason.startswith("codex-"):
            continue
        if product == "cursor" and reason.startswith("codex-"):
            continue
        label = reason_cn.get(reason, reason or "-")
        st.markdown(f"- `{b.get('name')}` · {label}")
        shown += 1
    if shown == 0:
        st.caption("尚无本台备份（归档/硬删时自动生成）")
    if st.button("清空列表缓存并刷新", use_container_width=True):
        _bust_caches()
        st.rerun()

# =============================================================================
# Cursor 工作台
# =============================================================================
if product == "cursor":
    tab_ws, tab_chats, tab_titles, tab_maint, tab_help = st.tabs(
        ["工作区", "对话", "标题", "维护", "说明"]
    )

    with tab_ws:
        st.markdown(
            '<p class="hint">普通删除：清列表/缓存。硬删除：再清该工作区关联对话与 ~/.cursor 旁路缓存。<b>从不删磁盘源码</b>。</p>',
            unsafe_allow_html=True,
        )
        if not ws_store.ok():
            st.error(f"找不到 state.vscdb：`{ws_store.db_path}`")
        else:
            allow_write = write_guard("cursor", "force_write_ws")

            f1, f2, f3, f4 = st.columns([2.2, 1.0, 1.0, 0.85])
            with f1:
                q_ws = st.text_input(
                    "筛选",
                    key="ws_list_filter",
                    placeholder="路径 / 名称",
                    label_visibility="collapsed",
                )
            with f2:
                only_ghost = st.checkbox("只看幽灵", value=False)
            with f3:
                ws_hard = st.toggle("硬删除", value=False, key="ws_hard_toggle")
            with f4:
                if st.button("刷新", key="ws_refresh", use_container_width=True):
                    _bust_caches()
                    st.rerun()

            ws_del_tx = False
            ws_del_sidecar = True
            if ws_hard:
                st.markdown(
                    '<div class="danger-banner">硬删除只清 Cursor 侧数据，不会动项目源码，也不会动 Codex 会话。</div>',
                    unsafe_allow_html=True,
                )
                h1, h2 = st.columns(2)
                with h1:
                    ws_del_tx = st.checkbox(
                        "同时删除 agent-transcripts",
                        value=True,
                        key="ws_hard_del_transcript",
                        help="硬删关联对话时，一并删 %USERPROFILE%\\.cursor\\projects\\...\\agent-transcripts",
                    )
                with h2:
                    ws_del_sidecar = st.checkbox(
                        "删除 .cursor/projects 旁路目录",
                        value=True,
                        key="ws_hard_del_sidecar",
                        help="删掉映射到该路径的 ~/.cursor/projects/<slug> 等缓存目录（不是你的项目源码）",
                    )
                st.caption(
                    "硬删除：列表 + workspaceStorage + 绑定该路径的对话(headers/Data/bubble) "
                    "+ 可选 transcript / .cursor 旁路。项目盘符下的源码文件夹不会动。"
                )

            items = list(load_workspaces())
            if q_ws.strip():
                ql = q_ws.strip().lower()
                items = [
                    i
                    for i in items
                    if ql in i.path.lower() or ql in i.display_name.lower()
                ]
            if only_ghost:
                items = [i for i in items if not i.exists]

            m1, m2, m3 = st.columns(3)
            m1.metric("可见", len(items))
            m2.metric("幽灵", sum(1 for i in items if not i.exists))
            m3.metric("repo", sum(1 for i in items if i.kind == "repo"))

            view_items = items[:300]
            s1, s2, s3 = st.columns([1, 1, 3.2])
            with s1:
                if st.button("全选", key="ws_select_all", use_container_width=True):
                    st.session_state["ws_table"] = {
                        "selection": {
                            "rows": list(range(len(view_items))),
                            "columns": [],
                            "cells": [],
                        }
                    }
                    st.rerun()
            with s2:
                if st.button("取消全选", key="ws_select_none", use_container_width=True):
                    st.session_state["ws_table"] = {
                        "selection": {"rows": [], "columns": [], "cells": []}
                    }
                    st.rerun()
            with s3:
                st.caption("点表格左侧勾选，或用全选 / 取消全选。")

            rows = []
            for item in view_items:
                rows.append(
                    {
                        "名称": item.display_name,
                        "状态": "幽灵"
                        if not item.exists
                        else ("repo" if item.kind == "repo" else "本地"),
                        "路径": item.path,
                        "来源": ", ".join(item.sources),
                    }
                )
            df = pd.DataFrame(rows)
            event = st.dataframe(
                df,
                width="stretch",
                hide_index=True,
                height=min(520, 48 + 35 * max(len(df), 1)),
                on_select="rerun",
                selection_mode="multi-row",
                key="ws_table",
                column_config={
                    "名称": st.column_config.TextColumn(width="medium"),
                    "状态": st.column_config.TextColumn(width="small"),
                    "路径": st.column_config.TextColumn(width="large"),
                    "来源": st.column_config.TextColumn(width="medium"),
                },
            )
            sel_idx = list(event.selection.rows) if event and event.selection else []
            a1, a2 = st.columns([1.3, 2.7])
            del_label = (
                f"硬删除选中 ({len(sel_idx)})" if ws_hard else f"删除选中 ({len(sel_idx)})"
            )
            with a1:
                do_del = st.button(
                    del_label,
                    type="primary",
                    disabled=not sel_idx or not allow_write,
                    use_container_width=True,
                    key="ws_batch_del",
                )
            with a2:
                st.caption(
                    "远程 SSH/WSL 也可清。硬删只清 Cursor 侧数据，不删磁盘源码。"
                    if ws_hard
                    else "普通删除：只清列表/workspaceStorage 缓存，不删磁盘源码。"
                )
            if do_del and allow_write:
                from cursor_workspace_store import normalize_path_key

                paths = [view_items[i].path for i in sel_idx if 0 <= i < len(view_items)]
                reason = "workspace-hard-remove" if ws_hard else "workspace-remove"
                bak = backup_workspace_paths(store, paths, reason=reason)
                total_chats = 0
                sidecar_n = 0
                if ws_hard:
                    from backup import backup_chats

                    chat_recs = load_chats_light()
                    for p in paths:
                        pn = normalize_path_key(p)
                        ids = [
                            r.composer_id
                            for r in chat_recs
                            if r.composer_id
                            and normalize_path_key(r.workspace_path or "") == pn
                        ]
                        ids = list(dict.fromkeys(ids))
                        if ids:
                            backup_chats(
                                store, ids, reason="workspace-hard-remove-chats"
                            )
                        info = ws_store.hard_remove_workspace(
                            p,
                            sync_store=store,
                            chat_ids=ids,
                            remove_transcripts=ws_del_tx,
                            remove_cursor_sidecar=ws_del_sidecar,
                        )
                        total_chats += int(info.get("chats") or 0)
                        sidecar_n += len(info.get("sidecar_dirs") or [])
                else:
                    for p in paths:
                        ws_store.remove_workspace(p)
                _bust_caches()
                if ws_hard:
                    msg = (
                        f"已硬删除 {len(paths)} 个工作区缓存 · 关联对话 {total_chats} · "
                        f"旁路目录 {sidecar_n} · 请退出并重开 Cursor"
                    )
                else:
                    msg = f"已移除 {len(paths)} 条 · 请退出并重开 Cursor"
                if bak:
                    msg += f" · 备份 `{bak.name}`"
                st.success(msg)
                st.rerun()

    with tab_chats:
        st.markdown(
            '<p class="hint">先选项目。归档/硬删前自动轻量备份（headers + composerData，不含巨型 bubble 正文）。只影响 Cursor。</p>',
            unsafe_allow_html=True,
        )
        allow_write = write_guard("cursor", "force_write_chats")

        controls = st.columns([0.9, 1.0, 1.1, 0.95, 1.4])
        with controls[0]:
            if st.button("刷新", key="chat_refresh", use_container_width=True):
                _bust_caches()
                st.rerun()
        with controls[1]:
            show_arch = st.checkbox("含归档", value=False)
        with controls[2]:
            only_sidebar = st.checkbox("侧边栏同源", value=False)
        with controls[3]:
            hard = st.toggle("硬删除", value=False)
        with controls[4]:
            q = st.text_input(
                "搜索",
                key="chat_q_simple",
                placeholder="标题",
                label_visibility="collapsed",
            )

        del_tx = False
        if hard:
            st.markdown(
                '<div class="danger-banner">硬删除会清 Cursor composer / bubble，不会删除 Codex ~/.codex/sessions。</div>',
                unsafe_allow_html=True,
            )
            del_tx = st.checkbox(
                "同时删除本地 agent-transcripts 文件夹",
                value=False,
                key="hard_del_transcript",
                help="勾选后会删 %USERPROFILE%\\.cursor\\projects\\...\\agent-transcripts\\<id>",
            )
            st.caption(
                "硬删除：composerHeaders + composerData + bubble/checkpoint 等（按前缀精确删）。"
                "轻量备份不含 bubble。删完后文件体积不会立刻变小，需到「维护」页压缩库。"
            )

        records = load_chats_light()
        hdr_ids = header_id_set()

        groups: dict[str, list] = {}
        labels: dict[str, str] = {}
        seen: set[str] = set()
        ql = q.strip().lower()
        for r in records:
            if r.composer_id in seen:
                continue
            if only_sidebar and r.composer_id not in hdr_ids:
                continue
            if not show_arch and r.is_archived:
                continue
            if ql and ql not in (r.cursor_name + r.composer_id).lower():
                continue
            seen.add(r.composer_id)
            label = workspace_label(r)
            gid = label.casefold()
            labels.setdefault(gid, label)
            groups.setdefault(gid, []).append(r)

        for gid in groups:
            groups[gid].sort(key=lambda x: x.last_updated, reverse=True)

        def group_rank(g: str) -> tuple:
            label = labels[g]
            unbound = 1 if ("未绑定" in label or label.startswith("(slug)")) else 0
            latest = max((x.last_updated for x in groups[g]), default=0)
            return (unbound, -latest)

        ordered = sorted(groups.keys(), key=group_rank)
        if not ordered:
            st.info("没有匹配的对话")
        else:
            options = []
            for g in ordered:
                lab = labels[g]
                short = Path(lab).name if not lab.startswith("(") else lab
                options.append(f"{short}  ·  {len(groups[g])} 条")

            pick = st.selectbox(
                "项目", options, key="chat_ws_pick", label_visibility="collapsed"
            )
            try:
                gid = ordered[options.index(pick)]
            except ValueError:
                gid = ordered[0]
            flat = groups[gid]
            n_side = sum(1 for r in flat if r.composer_id in hdr_ids)

            table_key = f"chat_table_{abs(hash(gid)) % 10**12}"

            c1, c2, c3 = st.columns(3)
            c1.metric("本项目", len(flat))
            c2.metric("侧边栏同源", n_side)
            c3.metric("仅 Data", len(flat) - n_side)

            cs1, cs2, cs3 = st.columns([1, 1, 3])
            with cs1:
                if st.button("全选", key="chat_select_all", use_container_width=True):
                    st.session_state[table_key] = {
                        "selection": {
                            "rows": list(range(len(flat))),
                            "columns": [],
                            "cells": [],
                        }
                    }
                    st.rerun()
            with cs2:
                if st.button("取消全选", key="chat_select_none", use_container_width=True):
                    st.session_state[table_key] = {
                        "selection": {"rows": [], "columns": [], "cells": []}
                    }
                    st.rerun()
            with cs3:
                st.caption("「全选」勾当前项目列表；也可用下方「本项目全部」直接操作。")

            chat_rows = []
            for r in flat:
                chat_rows.append(
                    {
                        "标题": r.cursor_name or "(untitled)",
                        "时间": fmt_ts(r.last_updated),
                        "来源": "侧边栏" if r.composer_id in hdr_ids else "仅Data",
                        "状态": "归档" if r.is_archived else "活跃",
                        "_id": r.composer_id,
                    }
                )
            cdf = pd.DataFrame(chat_rows)
            cevent = st.dataframe(
                cdf.drop(columns=["_id"]),
                width="stretch",
                hide_index=True,
                height=min(560, 48 + 35 * max(len(cdf), 1)),
                on_select="rerun",
                selection_mode="multi-row",
                key=table_key,
                column_config={
                    "标题": st.column_config.TextColumn(width="large"),
                    "时间": st.column_config.TextColumn(width="medium"),
                    "来源": st.column_config.TextColumn(width="small"),
                    "状态": st.column_config.TextColumn(width="small"),
                },
            )
            crow = list(cevent.selection.rows) if cevent and cevent.selection else []
            ids = [flat[i].composer_id for i in crow if 0 <= i < len(flat)]

            b1, b2, b3 = st.columns([1.25, 1.45, 2])
            label = "硬删除选中" if hard else "归档选中"
            if b1.button(
                f"{label} ({len(ids)})",
                type="primary",
                disabled=not ids or not allow_write,
                use_container_width=True,
            ):
                if hard:
                    n = inv.hard_delete_many(ids, remove_transcript=del_tx)
                    st.success(
                        f"已硬删除 {n} 条"
                        + ("（含 transcript）" if del_tx else "")
                        + " · 已轻量备份 · 请退出并重开 Cursor"
                    )
                else:
                    n = inv.archive_many(ids)
                    st.success(f"已归档 {n} 条 · 已轻量备份")
                _bust_caches()
                st.rerun()
            all_label = "硬删除本项目全部" if hard else "归档本项目全部"
            if b2.button(all_label, disabled=not allow_write, use_container_width=True):
                all_ids = [r.composer_id for r in flat]
                if hard:
                    n = inv.hard_delete_many(all_ids, remove_transcript=del_tx)
                    st.success(
                        f"已硬删除 {n} 条"
                        + ("（含 transcript）" if del_tx else "")
                        + " · 已轻量备份 · 请退出并重开 Cursor"
                    )
                else:
                    n = inv.archive_many(all_ids)
                    st.success(f"已归档 {n} 条 · 已轻量备份")
                _bust_caches()
                st.rerun()
            b3.caption(f"`{labels[gid]}`")

    with tab_titles:
        st.markdown(
            '<p class="hint">Rename 写在 composerData.name。默认不扫全文；需要时再点扫描。只写 Cursor 库。</p>',
            unsafe_allow_html=True,
        )
        allow_write = write_guard("cursor", "force_write_titles")
        if st.button("扫描缺标题（读 transcript，稍慢）", key="title_scan"):
            with st.spinner("扫描中…"):
                st.session_state["title_records"] = inv.list_chats(light=False)
            st.rerun()

        records = st.session_state.get("title_records")
        if not records:
            st.info("点上方按钮后再编辑 / 导出。")
        else:
            need = [
                r
                for r in records
                if (not r.is_archived)
                and (r.title_quality != "ok" or not r.has_official_name)
            ]
            st.metric("待补标题", len(need))
            if st.button(
                "一键填充缺 name", type="primary", disabled=not allow_write
            ):
                n = inv.batch_fill_missing_from_first_message(need, only_missing=True)
                st.success(f"已写回 {n} 条。请 Cursor Reload Window。")
                st.session_state.pop("title_records", None)
                st.rerun()

            q2 = st.text_input("筛选", key="title_filter", placeholder="标题关键字")
            seen_title_ids: set[str] = set()
            for r in need[:60]:
                if r.composer_id in seen_title_ids:
                    continue
                seen_title_ids.add(r.composer_id)
                if q2.strip() and q2.strip().lower() not in (
                    r.cursor_name + r.suggested_title + r.composer_id
                ).lower():
                    continue
                with st.expander(f"{r.cursor_name} · {fmt_ts(r.last_updated)}"):
                    st.caption(f"{r.composer_id} · {r.title_quality}")
                    st.text(r.first_user_preview)
                    new_title = st.text_input(
                        "标题",
                        value=r.override_title or r.suggested_title,
                        key=f"title_{r.composer_id}",
                    )
                    if st.button(
                        "应用", key=f"apply_{r.composer_id}", disabled=not allow_write
                    ):
                        actions = inv.apply_title_to_cursor(r.composer_id, new_title)
                        st.success(", ".join(actions))

            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(
                [
                    "composer_id",
                    "cursor_name",
                    "suggested_title",
                    "quality",
                    "project",
                    "workspace",
                    "transcript",
                ]
            )
            for r in records:
                w.writerow(
                    [
                        r.composer_id,
                        r.cursor_name,
                        r.suggested_title,
                        r.title_quality,
                        r.project_slug,
                        r.workspace_path,
                        r.transcript_path,
                    ]
                )
            st.download_button(
                "导出 CSV",
                data=buf.getvalue().encode("utf-8-sig"),
                file_name="cursor_chat_titles.csv",
                mime="text/csv",
            )

    with tab_maint:
        st.markdown(
            '<p class="hint">压缩 <code>state.vscdb</code>：硬删只删行不回收磁盘。'
            "必须先完全退出 Cursor。D 盘紧张时会先 VACUUM 到 C:\\Temp 再替换。</p>",
            unsafe_allow_html=True,
        )
        db_bytes = store.db_size_bytes()
        st.metric("当前 state.vscdb", f"{db_bytes / (1024**3):.2f} GB")
        st.code(str(store.db_path), language=None)
        c_run_now = process_running("Cursor.exe")
        if c_run_now:
            st.error("检测到 Cursor.exe 正在运行。请先完全退出再压缩。")
        allow_vac = write_guard("cursor", "force_write_vacuum")
        use_temp = st.checkbox(
            "经 C:\\Temp 中转（D 盘空闲不足时勾选）",
            value=True,
            key="vacuum_via_temp",
            help="VACUUM INTO 临时文件 → 校验 → 替换原库。原库会先改名为 .pre-vacuum 备份。",
        )
        if st.button(
            "压缩数据库（VACUUM）",
            type="primary",
            disabled=c_run_now or not allow_vac,
            use_container_width=True,
        ):
            import os
            import shutil
            from pathlib import Path as _P

            with st.spinner("正在压缩，大库可能需要数分钟…"):
                if use_temp:
                    tmp = _P(os.environ.get("TEMP", r"C:\Temp")) / "state.vscdb.vacuumed"
                    result = store.vacuum_database(into=tmp)
                    if result.get("ok") and tmp.is_file():
                        live = store.db_path
                        bak = live.with_suffix(
                            live.suffix + ".pre-vacuum"
                        )
                        try:
                            # 清掉残留锁文件
                            for side in (
                                live.with_name(live.name + "-wal"),
                                live.with_name(live.name + "-shm"),
                            ):
                                if side.exists():
                                    side.unlink()
                            if bak.exists():
                                bak.unlink()
                            live.replace(bak)
                            shutil.copy2(tmp, live)
                            try:
                                tmp.unlink()
                            except OSError:
                                pass
                            result["replaced"] = True
                            result["backup"] = str(bak)
                        except OSError as e:
                            result = {
                                "ok": False,
                                "error": f"替换失败: {e}",
                                "before": result.get("before"),
                            }
                else:
                    result = store.vacuum_database()
            if result.get("ok"):
                before = float(result.get("before") or 0) / (1024**3)
                after = float(result.get("after") or 0) / (1024**3)
                st.success(
                    f"完成：{before:.2f} GB → {after:.2f} GB"
                    + (
                        f"；旧库备份：`{result.get('backup')}`"
                        if result.get("backup")
                        else ""
                    )
                )
                _bust_caches()
            else:
                st.error(result.get("error") or "压缩失败")

    with tab_help:
        st.markdown(
            f"""
### Cursor 工作台

1. 双击 `open.vbs`：结束旧 8501 → 启动 → 打开网页  
2. 顶部切换到 **Cursor 工作台**  
3. 退出 Cursor 后再做删除类操作  

### 备份

- 归档 / 硬删 / 清工作区前自动写入 `{BACKUP_ROOT}`  
- 含 `composerHeaders` + `composerData` + 相关 ItemTable 键  
- **不含** `bubbleId` 正文（太大）

### 维护

- 对话列表改为按 id 精确读 `composerData`，避免扫整库卡死  
- 硬删后请到「维护」页做 VACUUM，否则 `state.vscdb` 体积不降  

### 隔离

Cursor 对话硬删 **不会** 删除 `~/.codex/sessions`。要清 Codex 会话，请切到 Codex 工作台。
"""
        )

# =============================================================================
# Codex 工作台
# =============================================================================
else:
    tab_sess, tab_sync, tab_mcp, tab_help = st.tabs(
        ["会话", "同步", "MCP", "说明"]
    )

    with tab_sess:
        st.markdown(
            '<p class="hint">按项目看 Codex 会话。归档会把 rollout 移到 archived_sessions；硬删清文件 + 索引 + SQLite 线程行。不碰 Cursor。</p>',
            unsafe_allow_html=True,
        )
        allow_write = write_guard("codex", "force_write_codex_sess")

        controls = st.columns([0.9, 1.0, 1.0, 0.95, 1.4])
        with controls[0]:
            if st.button("刷新", key="cx_refresh", use_container_width=True):
                _bust_caches()
                st.rerun()
        with controls[1]:
            show_arch = st.checkbox("含归档", value=False, key="cx_show_arch")
        with controls[2]:
            only_missing = st.checkbox("只看缺失", value=False, key="cx_only_missing")
        with controls[3]:
            hard = st.toggle("硬删除", value=False, key="cx_hard")
        with controls[4]:
            q = st.text_input(
                "搜索",
                key="cx_q",
                placeholder="标题 / 目录",
                label_visibility="collapsed",
            )

        if hard:
            st.markdown(
                '<div class="danger-banner">硬删除会移除 Codex rollout 与索引。超过 80MB 的会话只备份元数据。不会动 Cursor 对话。</div>',
                unsafe_allow_html=True,
            )

        records = list(load_codex_sessions())
        ql = q.strip().lower()
        filtered = []
        for r in records:
            if not show_arch and r.status == "archived":
                continue
            if only_missing and r.status != "missing":
                continue
            blob = f"{r.title} {r.cwd} {r.session_id}".lower()
            if ql and ql not in blob:
                continue
            filtered.append(r)

        groups: dict[str, list] = {}
        labels: dict[str, str] = {}
        for r in filtered:
            raw = (r.cwd or "").strip() or "(未绑定 · 无目录)"
            try:
                label = str(Path(raw)) if not raw.startswith("(") else raw
            except (OSError, ValueError):
                label = raw
            gid = label.casefold()
            labels.setdefault(gid, label)
            groups.setdefault(gid, []).append(r)
        for gid in groups:
            groups[gid].sort(key=lambda x: x.updated_at or x.created_at, reverse=True)

        def cx_rank(g: str) -> tuple:
            label = labels[g]
            unbound = 1 if label.startswith("(") else 0
            latest = max((x.updated_at or x.created_at for x in groups[g]), default=0)
            return (unbound, -latest)

        ordered = sorted(groups.keys(), key=cx_rank)
        m1, m2, m3 = st.columns(3)
        m1.metric("匹配", len(filtered))
        m2.metric("缺失", sum(1 for r in filtered if r.status == "missing"))
        m3.metric(
            "体积",
            fmt_size(sum(r.size_bytes for r in filtered)),
        )

        if not ordered:
            st.info("没有匹配的 Codex 会话")
        else:
            options = []
            for g in ordered:
                lab = labels[g]
                short = Path(lab).name if not lab.startswith("(") else lab
                options.append(f"{short}  ·  {len(groups[g])} 条")
            pick = st.selectbox(
                "项目", options, key="cx_ws_pick", label_visibility="collapsed"
            )
            try:
                gid = ordered[options.index(pick)]
            except ValueError:
                gid = ordered[0]
            flat = groups[gid]
            table_key = f"cx_table_{abs(hash(gid)) % 10**12}"

            cs1, cs2, cs3 = st.columns([1, 1, 3])
            with cs1:
                if st.button("全选", key="cx_select_all", use_container_width=True):
                    st.session_state[table_key] = {
                        "selection": {
                            "rows": list(range(len(flat))),
                            "columns": [],
                            "cells": [],
                        }
                    }
                    st.rerun()
            with cs2:
                if st.button("取消全选", key="cx_select_none", use_container_width=True):
                    st.session_state[table_key] = {
                        "selection": {"rows": [], "columns": [], "cells": []}
                    }
                    st.rerun()
            with cs3:
                st.caption("「全选」勾当前项目列表；缺失会话可直接硬删清索引。")

            status_cn = {"active": "活跃", "archived": "归档", "missing": "缺失"}
            rows = []
            for r in flat:
                rows.append(
                    {
                        "标题": r.title or "(untitled)",
                        "时间": fmt_ts_any(r.updated_at or r.created_at),
                        "状态": status_cn.get(r.status, r.status),
                        "体积": fmt_size(r.size_bytes),
                        "来源": r.source or "-",
                    }
                )
            cdf = pd.DataFrame(rows)
            cevent = st.dataframe(
                cdf,
                width="stretch",
                hide_index=True,
                height=min(560, 48 + 35 * max(len(cdf), 1)),
                on_select="rerun",
                selection_mode="multi-row",
                key=table_key,
                column_config={
                    "标题": st.column_config.TextColumn(width="large"),
                    "时间": st.column_config.TextColumn(width="medium"),
                    "状态": st.column_config.TextColumn(width="small"),
                    "体积": st.column_config.TextColumn(width="small"),
                    "来源": st.column_config.TextColumn(width="small"),
                },
            )
            crow = list(cevent.selection.rows) if cevent and cevent.selection else []
            picked_recs = [flat[i] for i in crow if 0 <= i < len(flat)]

            b1, b2, b3 = st.columns([1.25, 1.45, 2])
            label = "硬删除选中" if hard else "归档选中"
            if b1.button(
                f"{label} ({len(picked_recs)})",
                type="primary",
                disabled=not picked_recs or not allow_write,
                use_container_width=True,
                key="cx_do_sel",
            ):
                bak = backup_codex_sessions(
                    picked_recs,
                    reason="codex-hard-delete" if hard else "codex-archive",
                )
                if hard:
                    n = cx_store.hard_delete_many(picked_recs)
                    msg = f"已硬删除 {n} 条 Codex 会话"
                else:
                    n = cx_store.archive_many(picked_recs)
                    msg = f"已归档 {n} 条 Codex 会话（无文件的缺失项请改用硬删除）"
                if bak:
                    msg += f" · 备份 `{bak.name}`"
                st.success(msg + " · 请重启 Codex")
                _bust_caches()
                st.rerun()
            all_label = "硬删除本项目全部" if hard else "归档本项目全部"
            if b2.button(
                all_label,
                disabled=not allow_write or not flat,
                use_container_width=True,
                key="cx_do_all",
            ):
                bak = backup_codex_sessions(
                    flat, reason="codex-hard-delete" if hard else "codex-archive"
                )
                if hard:
                    n = cx_store.hard_delete_many(flat)
                    msg = f"已硬删除 {n} 条 Codex 会话"
                else:
                    n = cx_store.archive_many(flat)
                    msg = f"已归档 {n} 条 Codex 会话"
                if bak:
                    msg += f" · 备份 `{bak.name}`"
                st.success(msg + " · 请重启 Codex")
                _bust_caches()
                st.rerun()
            b3.caption(f"`{labels[gid]}`")

    with tab_sync:
        if not store.ok():
            st.info("未检测到 Codex 全局状态，同步页不可用。")
        else:
            st.markdown(
                '<p class="hint">只写 Codex「Keep imports in sync」。不会改 Cursor 对话或工作区。</p>',
                unsafe_allow_html=True,
            )
            allow_write = write_guard("codex", "force_write_sync")
            state = store.get_sync_state()
            groups_sel = store.categorize_selection(state.selection)

            c1, c2, c3 = st.columns(3)
            with c1:
                cur_on = st.checkbox(
                    "同步来源：Cursor", value=state.keep_cursor, key="prov_cursor"
                )
            with c2:
                cl_on = st.checkbox(
                    "同步来源：Claude Code",
                    value=state.keep_claude,
                    key="prov_claude",
                )
            with c3:
                st.caption(f"版本 = {state.version}")

            st.markdown("**大类**")
            f1, f2 = st.columns(2)
            sel_flags = {k: v for k, v in groups_sel["flags"]}
            chats_flag = f1.checkbox(
                "对话 chats（建议关）",
                value=bool(sel_flags.get("chats", False)),
                key="flag_chats",
            )
            projects_flag = f2.checkbox(
                "项目 projects",
                value=bool(sel_flags.get("projects", False)),
                key="flag_projects",
            )

            st.markdown("**配置项**")
            mcp_on = st.checkbox(
                "MCP（容易把 v0 等又同步回来）",
                value=any(v for _, v in groups_sel["MCP"]) if groups_sel["MCP"] else False,
                key="cat_mcp",
            )
            skills_on = st.checkbox(
                "技能 Skills",
                value=any(v for _, v in groups_sel["SKILLS"])
                if groups_sel["SKILLS"]
                else False,
                key="cat_skills",
            )
            config_on = st.checkbox(
                "配置 CONFIG",
                value=any(v for _, v in groups_sel["CONFIG"])
                if groups_sel["CONFIG"]
                else False,
                key="cat_config",
            )

            with st.expander("原始选择项", expanded=False):
                for k, v in sorted(state.selection.items()):
                    st.code(f"{'开 ' if v else '关 '}  {k}")

            bsave, bpreset = st.columns(2)
            if bsave.button(
                "保存",
                type="primary",
                use_container_width=True,
                disabled=not allow_write,
            ):
                state = store.set_provider(state, "cursor", cur_on)
                state = store.set_provider(state, "claude-code", cl_on)
                state.selection["chats"] = chats_flag
                state.selection["projects"] = projects_flag
                state = store.set_category_prefix(state, "MCP_SERVER_CONFIG", mcp_on)
                state = store.set_category_prefix(state, "SKILLS", skills_on)
                state = store.set_category_prefix(state, "CONFIG", config_on)
                store.set_sync_state(state)
                st.success("已写入 Codex 全局状态。请重启 Codex / ChatGPT。")
                st.rerun()
            if bpreset.button(
                "推荐：关闭 MCP + 对话同步",
                use_container_width=True,
                disabled=not allow_write,
            ):
                state = store.get_sync_state()
                state.selection["chats"] = False
                state = store.set_category_prefix(state, "MCP_SERVER_CONFIG", False)
                store.set_sync_state(state)
                st.success("已关闭。请重启 Codex。")
                st.rerun()

    with tab_mcp:
        st.markdown(
            '<p class="hint">对照查看。本页默认只读；改 MCP 请分别编辑 Cursor mcp.json 与 Codex config.toml。</p>',
            unsafe_allow_html=True,
        )
        mcp = store.read_mcp_servers()
        codex_mcp = store.read_codex_mcp_names()
        left, right = st.columns(2)
        with left:
            st.markdown("**Cursor mcp.json（只读对照）**")
            st.write(mcp or "（空）")
        with right:
            st.markdown("**Codex mcp_servers**")
            st.write(codex_mcp or "（无）")
        st.caption(
            "skills-cursor: "
            + ", ".join(store.list_skills(store.skills_cursor))[:400]
        )

    with tab_help:
        st.markdown(
            f"""
### Codex 工作台

1. 双击 `open.vbs`：结束旧 8501 → 启动 → 打开网页  
2. 顶部切换到 **Codex 工作台**  
3. 退出 Codex / ChatGPT 后再做删除类操作  

### 会话

- 来源：`session_index.jsonl` + `sessions/**/*.jsonl` + `state_*.sqlite`  
- 归档：rollout 移到 `archived_sessions/`  
- 硬删：文件 + 索引 + SQLite 线程行  
- 超过 80MB 的 rollout 只备份元数据  

### 备份

写入 `{BACKUP_ROOT}`，reason 以 `codex-` 开头。  

### 隔离

Codex 会话删除 **不会** 改 Cursor `state.vscdb`。要清 Cursor 对话，请切到 Cursor 工作台。
"""
        )

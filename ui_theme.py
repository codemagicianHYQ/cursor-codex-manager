# -*- coding: utf-8 -*-
"""Streamlit 主题：Cursor / Codex 两套独立视觉。"""
from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

THEMES = {
    "cursor": {
        "accent": "#5eead4",
        "accent_strong": "#2dd4bf",
        "glow_a": "rgba(94,234,212,.22)",
        "glow_b": "rgba(99,102,241,.20)",
        "btn": "#0f766e",
        "btn_hover": "#14b8a6",
        "word": "Cursor",
        "sub": "工作区 · 对话 · 标题",
    },
    "codex": {
        "accent": "#fbbf24",
        "accent_strong": "#f59e0b",
        "glow_a": "rgba(251,191,36,.20)",
        "glow_b": "rgba(249,115,22,.16)",
        "btn": "#b45309",
        "btn_hover": "#f59e0b",
        "word": "Codex",
        "sub": "会话 · 同步 · MCP",
    },
}


def inject_theme(product: str) -> None:
    t = THEMES.get(product, THEMES["cursor"])
    st.markdown(
        f"""
<style>
  :root {{
    --bg: #070b16;
    --bg-elev: #10182a;
    --bg-soft: #162036;
    --ink: #eef3ff;
    --muted: #93a0c0;
    --line: rgba(238,243,255,0.10);
    --line-strong: rgba(238,243,255,0.18);
    --accent: {t["accent"]};
    --accent-strong: {t["accent_strong"]};
    --glow-a: {t["glow_a"]};
    --glow-b: {t["glow_b"]};
    --ok: #34d399;
    --danger: #fb7185;
    --hover: #1c2740;
    --btn: {t["btn"]};
    --btn-hover: {t["btn_hover"]};
  }}

  html, body, [class*="css"] {{
    font-family: "Segoe UI Variable", "Segoe UI", "PingFang SC", "Microsoft YaHei UI", system-ui, sans-serif;
    color: var(--ink);
  }}
  code, pre, .stCode {{
    font-family: "Cascadia Code", Consolas, "JetBrains Mono", monospace !important;
  }}

  header[data-testid="stHeader"] {{
    background: rgba(7,11,22,0.72) !important;
    backdrop-filter: blur(16px);
    border-bottom: 1px solid var(--line) !important;
  }}
  [data-testid="stToolbar"] {{
    background: transparent !important;
    color: var(--ink) !important;
    min-height: 2.4rem !important;
  }}
  [data-testid="stToolbar"] button,
  [data-testid="stToolbar"] span,
  [data-testid="stToolbar"] svg {{
    color: var(--ink) !important;
    fill: var(--ink) !important;
  }}
  [data-testid="stAppDeployButton"],
  .stAppDeployButton,
  a[href*="share.streamlit"],
  [data-testid="stDecoration"] {{
    display: none !important;
  }}
  footer {{ display: none !important; }}

  .stApp, [data-testid="stAppViewContainer"] {{
    background: var(--bg) !important;
    color: var(--ink);
  }}
  [data-testid="stAppViewContainer"]::before {{
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    background:
      radial-gradient(900px 420px at 8% -8%, var(--glow-a), transparent 55%),
      radial-gradient(760px 380px at 92% 0%, var(--glow-b), transparent 58%),
      radial-gradient(640px 280px at 50% 110%, rgba(255,255,255,.04), transparent 60%),
      linear-gradient(180deg, #070b16 0%, #0a1224 100%);
  }}
  [data-testid="stAppViewContainer"]::after {{
    content: "";
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    opacity: .18;
    background-image:
      linear-gradient(rgba(238,243,255,.05) 1px, transparent 1px),
      linear-gradient(90deg, rgba(238,243,255,.05) 1px, transparent 1px);
    background-size: 48px 48px;
    mask-image: radial-gradient(ellipse at 50% 20%, #000 20%, transparent 75%);
  }}

  .block-container {{
    padding-top: 2.4rem !important;
    padding-bottom: 2.6rem;
    max-width: 1180px;
    position: relative;
    z-index: 1;
  }}

  h1 {{
    font-size: 1.7rem !important;
    font-weight: 720 !important;
    letter-spacing: -0.04em;
    margin-bottom: 0.1rem !important;
  }}
  h2, h3 {{ color: var(--ink) !important; }}
  [data-testid="stMetricValue"] {{ font-size: 1.4rem; font-weight: 700; color: var(--ink) !important; }}
  [data-testid="stMetricLabel"] {{ color: var(--muted) !important; }}
  [data-testid="stMetric"] {{
    background: linear-gradient(180deg, rgba(255,255,255,.04), rgba(255,255,255,.015));
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 0.55rem 0.75rem;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.04);
  }}

  .stTabs [data-baseweb="tab-list"] {{
    gap: 0.2rem;
    border-bottom: 1px solid var(--line) !important;
    background: transparent !important;
  }}
  .stTabs [data-baseweb="tab"] {{
    height: 2.5rem;
    padding: 0 1rem !important;
    background: transparent !important;
    color: var(--muted) !important;
    border-radius: 10px 10px 0 0 !important;
    font-weight: 600 !important;
  }}
  .stTabs [data-baseweb="tab"] * {{ color: inherit !important; }}
  .stTabs [data-baseweb="tab"]:hover {{
    background: var(--hover) !important;
    color: var(--ink) !important;
  }}
  .stTabs [aria-selected="true"] {{
    color: var(--ink) !important;
    box-shadow: inset 0 -2px 0 var(--accent) !important;
    background: rgba(255,255,255,.03) !important;
  }}

  div.stButton > button {{
    border-radius: 11px !important;
    border: 1px solid var(--line-strong) !important;
    background: linear-gradient(180deg, #182238, #121a2c) !important;
    color: var(--ink) !important;
    font-weight: 600 !important;
    box-shadow: 0 8px 20px rgba(0,0,0,.18);
    transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease;
  }}
  div.stButton > button p, div.stButton > button span {{ color: inherit !important; }}
  div.stButton > button:hover,
  div.stButton > button:focus {{
    background: var(--hover) !important;
    border-color: var(--accent) !important;
    color: #fff !important;
    transform: translateY(-1px);
    box-shadow: 0 0 0 1px color-mix(in srgb, var(--accent) 35%, transparent), 0 10px 24px rgba(0,0,0,.22);
  }}
  div.stButton > button[kind="primary"],
  div.stButton > button[data-testid="baseButton-primary"] {{
    background: linear-gradient(180deg, var(--btn-hover), var(--btn)) !important;
    border-color: color-mix(in srgb, var(--accent) 70%, #fff) !important;
    color: #041016 !important;
    text-shadow: 0 1px 0 rgba(255,255,255,.15);
  }}
  div.stButton > button[kind="primary"]:hover,
  div.stButton > button[data-testid="baseButton-primary"]:hover {{
    background: var(--accent) !important;
    color: #041016 !important;
  }}
  div.stButton > button:disabled {{ opacity: .42 !important; color: var(--muted) !important; transform: none !important; }}

  [data-testid="stTextInput"] input,
  [data-baseweb="select"] > div,
  [data-testid="stCode"] {{
    background: var(--bg-elev) !important;
    color: var(--ink) !important;
    border-color: var(--line-strong) !important;
  }}
  [data-testid="stTextInput"] input {{
    border-radius: 10px !important;
  }}

  div[data-testid="stDataFrame"],
  [data-testid="stDataFrameResizable"] {{
    border: 1px solid var(--line) !important;
    border-radius: 14px !important;
    background: rgba(16,24,42,.88) !important;
    overflow: hidden !important;
    box-shadow: 0 18px 40px rgba(0,0,0,.22);
  }}

  .hint {{ color: var(--muted); font-size: 0.88rem; line-height: 1.55; margin: 0.15rem 0 0.85rem; }}
  [data-testid="stCaption"], .stCaption {{ color: var(--muted) !important; }}

  .brand-kicker {{
    display: inline-flex;
    align-items: center;
    gap: .4rem;
    font-size: .72rem;
    letter-spacing: .16em;
    text-transform: uppercase;
    color: var(--accent);
    font-weight: 700;
    margin-bottom: .25rem;
  }}
  .brand-title {{
    font-size: 1.85rem;
    font-weight: 760;
    letter-spacing: -0.045em;
    line-height: 1.15;
    margin: 0 0 .35rem;
    background: linear-gradient(120deg, #fff 10%, var(--accent) 78%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }}
  .hero-card {{
    border: 1px solid var(--line);
    background:
      linear-gradient(160deg, color-mix(in srgb, var(--accent) 14%, transparent), rgba(16,24,42,.92));
    border-radius: 16px;
    padding: 0.95rem 1.1rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 16px 40px rgba(0,0,0,.2), inset 0 1px 0 rgba(255,255,255,.05);
    backdrop-filter: blur(10px);
  }}
  .status-pill {{
    display: inline-flex;
    align-items: center;
    gap: .35rem;
    padding: 0.18rem 0.62rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 650;
    margin: 0 .28rem .28rem 0;
    border: 1px solid var(--line);
    background: rgba(16,24,42,.75);
  }}
  .status-pill::before {{
    content: "";
    width: .46rem;
    height: .46rem;
    border-radius: 50%;
    background: var(--muted);
    box-shadow: 0 0 0 3px rgba(147,160,192,.12);
  }}
  .pill-on {{ color: var(--ok); border-color: rgba(52,211,153,.35); background: rgba(52,211,153,.10); }}
  .pill-on::before {{
    background: var(--ok);
    box-shadow: 0 0 10px var(--ok);
    animation: pulse 1.8s ease-in-out infinite;
  }}
  .pill-off {{ color: var(--muted); }}
  @keyframes pulse {{
    0%, 100% {{ opacity: 1; }}
    50% {{ opacity: .45; }}
  }}

  [data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #0a1020, #070b16) !important;
    border-right: 1px solid var(--line) !important;
  }}
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {{ color: var(--ink); }}
  [data-testid="stSidebar"] pre,
  [data-testid="stSidebar"] code,
  [data-testid="stSidebar"] [data-testid="stCode"] {{
    background: var(--bg-elev) !important;
    color: var(--ink) !important;
    border: 1px solid var(--line) !important;
  }}
  [data-testid="stSidebarCollapsedControl"],
  button[kind="headerNoPadding"] {{
    color: var(--ink) !important;
    background: var(--bg-elev) !important;
    border: 1px solid var(--line) !important;
  }}
  [data-testid="stSidebarCollapsedControl"] svg,
  button[kind="headerNoPadding"] svg {{
    fill: var(--ink) !important;
    color: var(--ink) !important;
  }}

  [data-testid="stAlert"] {{
    border-radius: 12px !important;
    border: 1px solid var(--line) !important;
    backdrop-filter: blur(8px);
  }}

  [data-baseweb="popover"],
  [data-baseweb="menu"],
  [role="menu"],
  [data-testid="stMainMenuPopover"],
  ul[role="menu"] {{
    color: #eef3ff !important;
    background-color: #121a2c !important;
  }}
  [data-baseweb="popover"] *,
  [data-baseweb="menu"] *,
  [role="menu"] *,
  [data-testid="stMainMenuPopover"] * {{
    color: #eef3ff !important;
  }}
  [data-baseweb="popover"] svg,
  [role="menu"] svg,
  [data-testid="stMainMenuPopover"] svg {{
    fill: #eef3ff !important;
    color: #eef3ff !important;
  }}
  [data-baseweb="popover"] li:hover,
  [role="menuitem"]:hover,
  [data-baseweb="menu"] li:hover {{
    background: #1c2740 !important;
    color: #ffffff !important;
  }}
  [data-testid="stToolbar"] [aria-label*="theme" i],
  [data-testid="stToolbar"] [aria-label*="Theme"],
  [data-testid="stMainMenuPopover"] [data-testid="stThemeSelector"],
  button[aria-label="System"],
  button[aria-label="Light"],
  button[aria-label="Dark"],
  button[aria-label="跟随系统"],
  button[aria-label="浅色"],
  button[aria-label="深色"] {{
    display: none !important;
  }}

  /* 产品切换：胶囊单选 */
  div[role="radiogroup"] {{
    display: flex !important;
    gap: .35rem;
    padding: .28rem;
    width: fit-content;
    background: rgba(255,255,255,.04);
    border: 1px solid var(--line);
    border-radius: 999px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.04);
  }}
  div[role="radiogroup"] label {{
    padding: .42rem 1.05rem !important;
    border-radius: 999px !important;
    color: var(--muted) !important;
    font-weight: 700 !important;
  }}
  div[role="radiogroup"] label:has(input:checked) {{
    background: linear-gradient(180deg, color-mix(in srgb, var(--accent) 28%, #182238), #121a2c) !important;
    color: var(--ink) !important;
    box-shadow: 0 0 0 1px color-mix(in srgb, var(--accent) 45%, transparent);
  }}

  .danger-banner {{
    border: 1px solid rgba(251,113,133,.35);
    background: rgba(251,113,133,.10);
    color: #fecdd3;
    border-radius: 12px;
    padding: .65rem .85rem;
    margin: .4rem 0 .8rem;
    font-size: .86rem;
  }}
  .split-note {{
    border-left: 3px solid var(--accent);
    padding: .15rem 0 .15rem .75rem;
    color: var(--muted);
    font-size: .86rem;
    margin: 0 0 .9rem;
  }}
</style>
""",
        unsafe_allow_html=True,
    )


def inject_i18n() -> None:
    components.html(
        """
<script>
(function () {
  const map = {
    "Rerun": "重新运行",
    "Always rerun": "始终重新运行",
    "Auto rerun": "自动重新运行",
    "Clear cache": "清除缓存",
    "Print": "打印",
    "Record a screencast": "录制屏幕",
    "Record screen": "录制屏幕",
    "Settings": "设置",
    "About": "关于",
    "Main menu": "主菜单",
    "Developer options": "开发者选项",
    "Made with Streamlit": "基于 Streamlit",
    "File change.": "文件已更改。",
    "Source file changed.": "源文件已更改。",
  };
  function walk(node) {
    if (!node) return;
    if (node.nodeType === 3) {
      const t = node.nodeValue;
      if (!t) return;
      const s = t.trim();
      if (map[s]) node.nodeValue = t.replace(s, map[s]);
      return;
    }
    for (const c of node.childNodes) walk(c);
  }
  function apply() {
    try {
      const root = window.parent.document;
      root.querySelectorAll('button').forEach((btn) => {
        const a = (btn.getAttribute('aria-label') || '') + (btn.textContent || '');
        if (/^(System|Light|Dark|跟随系统|浅色|深色)$/.test(a.trim()) ||
            /跟随系统|浅色|深色|System|Light|Dark/.test(a) && btn.closest('[role="menu"], [data-baseweb="popover"]')) {
          const row = btn.closest('[class*="emotion"]') || btn.parentElement;
          if (row && row.querySelectorAll('button').length <= 3) {
            row.style.display = 'none';
          }
          btn.style.display = 'none';
        }
      });
      const scopes = [
        root.querySelector('[data-testid="stToolbar"]'),
        root.querySelector('[data-testid="stHeader"]'),
        root.querySelector('#MainMenu'),
        ...root.querySelectorAll('[data-baseweb="popover"]'),
        ...root.querySelectorAll('[data-baseweb="menu"]'),
        ...root.querySelectorAll('[role="menu"]'),
        ...root.querySelectorAll('[role="listbox"]'),
      ].filter(Boolean);
      scopes.forEach(walk);
      root.querySelectorAll("[aria-label]").forEach((el) => {
        const a = el.getAttribute("aria-label");
        if (a && map[a]) el.setAttribute("aria-label", map[a]);
      });
    } catch (e) {}
  }
  apply();
  try {
    new MutationObserver(apply).observe(window.parent.document.body, {
      childList: true, subtree: true, characterData: true
    });
  } catch (e) {}
})();
</script>
""",
        height=0,
    )

import ast
import base64
import html
import json
import os
import random
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="GhostCode | Python Static Analyzer",
    page_icon="👻",
    layout="wide",
)

HERO_IMAGE_MAX_BYTES = 800 * 1024
HERO_IMAGE_FORMATS = (
    (".webp", "image/webp"),
    (".jpg", "image/jpeg"),
    (".jpeg", "image/jpeg"),
    (".png", "image/png"),
)
SCAN_SPINNER_MESSAGES = (
    "Summoning the spirits...",
    "Rattling the chains...",
    "Checking under the bed...",
    "Asking the ghosts to confess...",
    "Consulting the haunted archives...",
    "Following the ectoplasm...",
)


@st.cache_data(show_spinner=False)
def cached_hero_data_uri(image_path, modified_ns, expected_size, mime_type):
    path = Path(image_path)
    try:
        current_stat = path.stat()
        if current_stat.st_mtime_ns != modified_ns or current_stat.st_size != expected_size:
            return None
        if current_stat.st_size > HERO_IMAGE_MAX_BYTES:
            return None
        image_bytes = path.read_bytes()
    except OSError:
        return None

    if len(image_bytes) != expected_size or len(image_bytes) > HERO_IMAGE_MAX_BYTES:
        return None
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def load_hero_background():
    assets_dir = Path(__file__).parent / "assets"
    for extension, mime_type in HERO_IMAGE_FORMATS:
        image_path = assets_dir / f"hero-bg{extension}"
        try:
            if not image_path.is_file():
                continue
            image_stat = image_path.stat()
        except OSError:
            return None

        if image_stat.st_size > HERO_IMAGE_MAX_BYTES:
            return None
        return cached_hero_data_uri(
            str(image_path), image_stat.st_mtime_ns, image_stat.st_size, mime_type
        )
    return None


hero_image_data_uri = load_hero_background()

# --------------------------- VISUAL DESIGN ---------------------------

st.markdown(
    '''
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Space+Grotesk:wght@400;500;600;700&display=swap');
    :root { --bg:#090811; --panel:#171326; --line:#382b50; --muted:#aaa3bd;
            --text:#f5f1ff; --violet:#a879ff; --orange:#ff9b54; --green:#65ddb0; }
    .stApp {
      background: radial-gradient(ellipse at 8% 2%,rgba(116,66,185,.31),transparent 37%),
                  radial-gradient(ellipse at 96% 8%,rgba(255,112,54,.2),transparent 30%),
                  radial-gradient(ellipse at 50% 100%,rgba(82,40,107,.2),transparent 48%),var(--bg);
      color:var(--text); font-family:'Space Grotesk',sans-serif;
    }
    .block-container { max-width:1280px; padding:2.4rem 1.5rem 3rem; }
    [data-testid="stHeader"] { background:transparent; }
    .topline { display:flex; justify-content:space-between; color:var(--muted); margin-bottom:18px;
      font:11px 'DM Mono',monospace; letter-spacing:1.7px; }
    .hero { position:relative; overflow:hidden; padding:42px 44px; margin-bottom:32px;
      border:1px solid #684a89; border-radius:24px;
      background:radial-gradient(circle at 88% 25%,rgba(255,155,84,.23),transparent 25%),
                 radial-gradient(circle at 8% 100%,rgba(113,64,174,.22),transparent 38%),
                 linear-gradient(120deg,#24183a,#171326 60%,#2a1931);
      box-shadow:0 18px 55px rgba(0,0,0,.3),0 0 35px rgba(121,71,164,.12); }
    .hero:before,.hero:after { z-index:0; pointer-events:none; }
    .hero > * { position:relative; z-index:1; max-width:58%; }
    .hero:before { content:'🎃'; position:absolute; right:24%; bottom:0; font-size:45px;
      opacity:.2; filter:drop-shadow(0 0 12px rgba(255,133,61,.55)); }
    .hero:after { content:'👻'; position:absolute; right:8%; top:5px; font-size:100px; opacity:.2;
      animation:ghost-float 5s ease-in-out infinite; }
    @keyframes ghost-float { 0%,100% { transform:translateY(0) rotate(-4deg); }
      50% { transform:translateY(-12px) rotate(4deg); } }
    .eyebrow { color:var(--orange); font:11px 'DM Mono',monospace; letter-spacing:2.4px; text-transform:uppercase; }
    .hero-seal { display:inline-flex; align-items:center; gap:8px; padding:6px 10px;
      margin-bottom:16px;
      border:1px solid #86533f; border-radius:5px; background:rgba(42,22,29,.72);
      color:#ffc18e; font:10px 'DM Mono',monospace; letter-spacing:1.6px; text-transform:uppercase; }
    .hero h1 { margin:12px 0 6px; color:var(--text); font-size:clamp(42px,6vw,66px);
      font-weight:700; letter-spacing:-2px; line-height:1; }
    .hero h1 span { color:var(--orange); }
    .hero p { max-width:55%; color:#d5cde3; font-size:16px; line-height:1.65; }
    .hero-tag { display:inline-block; margin-top:12px; padding:8px 12px; border:1px solid #594373;
      border-radius:30px; background:#100d1d; color:#e8dcff; font:10px 'DM Mono',monospace; }
    .kicker { margin:8px 0; color:#ffb16e; font:10px 'DM Mono',monospace; letter-spacing:2px; }
    .section-title { color:var(--text); font-size:24px; font-weight:700; margin-bottom:4px; }
    .subtle { color:var(--muted); font-size:13px; margin-bottom:16px; }
    div[data-testid="stTextArea"] textarea { min-height:330px; background:#0d0b16;
      color:#eee6ff; border:1px solid #493667; border-radius:15px;
      font:13px 'DM Mono',monospace; line-height:1.65; }
    .editor-terminal { display:flex; align-items:center; gap:6px; min-height:32px;
      box-sizing:border-box; padding:0 12px; border:1px solid #493667; border-bottom:0;
      border-radius:15px 15px 0 0; background:#0d0b16; color:#aaa3bd;
      font:10px 'DM Mono',monospace; letter-spacing:.3px; }
    .editor-terminal .terminal-dots { display:flex; align-items:center; gap:5px; }
    .editor-terminal .terminal-dot { width:7px; height:7px; border-radius:50%; }
    .editor-terminal .terminal-dot.violet { background:#a879ff; }
    .editor-terminal .terminal-dot.orange { background:#ff9b54; }
    .editor-terminal .terminal-dot.green { background:#65ddb0; }
    .editor-terminal .terminal-label { margin-left:5px; }
    div[data-testid="stElementContainer"]:has(.editor-terminal) { margin-bottom:-1px; }
    div[data-testid="stTextArea"] textarea { border-radius:0 0 15px 15px; }
    div[data-testid="stTextArea"] textarea:focus { border-color:var(--violet);
      box-shadow:0 0 0 1px var(--violet),0 0 22px rgba(168,121,255,.12); }
    .scanner { padding:20px; border:1px solid #57406e; border-radius:16px;
      background:radial-gradient(ellipse at 100% 0%,rgba(168,121,255,.1),transparent 55%),
                 linear-gradient(145deg,#19152a,#100e1a);
      box-shadow:0 12px 32px rgba(0,0,0,.2),inset 0 1px rgba(255,255,255,.025); }
    .scanner-title { color:var(--text); font-weight:700; margin-bottom:12px; }
    .engine { display:flex; justify-content:space-between; padding:11px 0;
      border-bottom:1px solid #302744; color:#d6d0e4; font-size:13px; }
    .ready { color:var(--green); font:10px 'DM Mono',monospace; }
    .unavailable { color: var(--orange); font: 10px 'DM Mono', monospace; }
    .safe { margin-top:14px; padding:11px; border:1px solid #285d4e; border-radius:10px;
      background:#10251f; color:#b9f1dc; font-size:12px; }
    .stButton>button,.stDownloadButton>button { min-height:48px; border:1px solid #bd8cff;
      border-radius:12px; background:linear-gradient(100deg,#8151d8,#a34ebc);
      color:white; font-weight:700; box-shadow:0 8px 24px rgba(129,81,216,.24),0 0 18px rgba(255,129,69,.08);
      transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease; }
    .stButton>button:hover,.stDownloadButton>button:hover { border-color:#ffb16e; color:white;
      transform:translateY(-2px); box-shadow:0 10px 24px rgba(129,81,216,.28),0 0 18px rgba(255,129,69,.14); }
    .metric { padding:17px; border:1px solid var(--line); border-radius:15px;
      background:linear-gradient(145deg,#19152a,#100e1a); }
    .metric-label { color:var(--muted); font:10px 'DM Mono',monospace; letter-spacing:1px; }
    .metric-value { margin-top:6px; color:var(--text); font-size:32px; font-weight:700; }
    .metric-hint { color:#8f87a3; font-size:11px; }
    .haunting { display:flex; align-items:center; gap:9px; margin:18px 0 12px;
      color:#e7e0f1; font-size:13px; font-weight:600; }
    .haunting-dot { width:10px; height:10px; border-radius:50%; box-shadow:0 0 14px currentColor; }
    .haunting.clean { color:#65ddb0; } .haunting.light { color:#ffdc8c; }
    .haunting.haunted { color:#ffad70; } .haunting.cursed { color:#ff8294; }
    .banner { margin:20px 0; padding:17px 20px; border:1px solid #684a8d;
      border-radius:14px; background:linear-gradient(100deg,rgba(129,81,216,.2),rgba(255,155,84,.08));
      color:#f5edff; font-weight:600; }
    .boo-scare { position:fixed; inset:0; z-index:10000; display:grid; place-items:center;
      overflow:hidden; pointer-events:none;
      background:radial-gradient(ellipse at center,rgba(15,10,25,.08) 18%,rgba(5,3,12,.88) 100%);
      animation:boo-vignette-gentle 1.8s ease-out forwards; }
    .boo-scare.boo-severe { animation-name:boo-vignette-severe; }
    .boo-ghost { position:absolute; left:50%; bottom:-40vh; z-index:1; line-height:1;
      font-size:clamp(120px,32vw,390px); filter:drop-shadow(0 0 22px rgba(168,121,255,.9));
      transform:translateX(-50%) scale(.08); animation:boo-rush-gentle 1.8s cubic-bezier(.16,.78,.28,1) forwards; }
    .boo-severe .boo-ghost { font-size:clamp(190px,42vw,520px); animation-name:boo-rush-severe; }
    .boo-copy { position:absolute; top:23%; left:50%; z-index:2; margin:0;
      color:#fff7ed; font:700 clamp(48px,12vw,142px)/.95 'Space Grotesk',sans-serif;
      letter-spacing:-.075em; white-space:nowrap; text-shadow:0 0 10px #ff9b54,0 0 24px #a879ff,5px 5px 0 #401b5c;
      -webkit-text-stroke:1px #ffd0a1; transform:translate(-50%,18px) rotate(-5deg) scale(.45);
      opacity:0; animation:boo-title 1.8s cubic-bezier(.18,.75,.3,1) forwards; }
    @keyframes boo-vignette-gentle {
      0% { opacity:0; visibility:visible; transform:translate(0,0); }
      8% { opacity:1; }
      13% { transform:translate(-2px,1px); }
      18% { transform:translate(2px,-1px); }
      23% { transform:translate(-1px,0); }
      30%,64% { opacity:1; transform:translate(0,0); }
      100% { opacity:0; visibility:hidden; transform:translate(0,0); }
    }
    @keyframes boo-vignette-severe {
      0% { opacity:0; visibility:visible; transform:translate(0,0); }
      7% { opacity:1; }
      11% { transform:translate(-7px,4px) rotate(-.25deg); }
      16% { transform:translate(7px,-4px) rotate(.25deg); }
      21% { transform:translate(-5px,3px); }
      27% { transform:translate(4px,-2px); }
      33%,62% { opacity:1; transform:translate(0,0); }
      100% { opacity:0; visibility:hidden; transform:translate(0,0); }
    }
    @keyframes boo-rush-gentle {
      0% { bottom:-40vh; opacity:0; transform:translateX(-50%) scale(.08); }
      12% { opacity:1; }
      58% { bottom:10vh; opacity:1; transform:translateX(-50%) scale(1.05); }
      82% { bottom:7vh; opacity:.95; transform:translateX(-50%) scale(1.35); }
      100% { bottom:4vh; opacity:0; transform:translateX(-50%) scale(1.6); }
    }
    @keyframes boo-rush-severe {
      0% { bottom:-45vh; opacity:0; transform:translateX(-50%) scale(.06); }
      10% { opacity:1; }
      54% { bottom:8vh; opacity:1; transform:translateX(-50%) scale(1.3); }
      78% { bottom:4vh; opacity:.95; transform:translateX(-50%) scale(1.7); }
      100% { bottom:2vh; opacity:0; transform:translateX(-50%) scale(2.05); }
    }
    @keyframes boo-title {
      0%,12% { opacity:0; transform:translate(-50%,24px) rotate(-5deg) scale(.45); }
      28% { opacity:1; transform:translate(-50%,0) rotate(-5deg) scale(1.08); }
      43%,70% { opacity:1; transform:translate(-50%,0) rotate(-5deg) scale(1); }
      100% { opacity:0; transform:translate(-50%,-12px) rotate(-5deg) scale(1.12); }
    }
    @keyframes boo-static-fade { 0%,70% { opacity:1; visibility:visible; }
      100% { opacity:0; visibility:hidden; } }
    .finding { margin:12px 0; padding:18px 20px; border:1px solid var(--line);
      border-left:4px solid var(--violet); border-radius:13px;
      background:linear-gradient(120deg,#171326,#100e1a); }
    .finding-head { display:flex; flex-wrap:wrap; align-items:center; gap:9px;
      margin-bottom:13px; color:var(--text); font-size:14px; font-weight:700; }
    .finding.critical-border { border-left-color:#ff8294; }
    .finding.high-border { border-left-color:#ff9baa; }
    .finding.medium-border { border-left-color:#ffdc8c; }
    .ghost-badge { display:inline-flex; align-items:center; justify-content:center;
      width:32px; height:32px; border:1px solid #594373; border-radius:50%;
      background:#241a35; font-size:17px; }
    .line-chip { padding:4px 8px; border:1px solid #514363; border-radius:7px;
      background:#100d1b; color:#d9c9f3; font:10px 'DM Mono',monospace; }
    .meta { color:var(--muted); font:10px 'DM Mono',monospace; }
    .pill { padding:3px 8px; border-radius:20px; font:10px 'DM Mono',monospace; }
    .high { color:#ff9baa; background:#3a1c2a; border:1px solid #713044; }
    .medium { color:#ffdc8c; background:#382e1b; border:1px solid #69552b; }
    .critical { color:#ff8294; background:#421b2b; border:1px solid #843448; }
    .finding p { margin:6px 0; color:#d8d1e5; font-size:13px; line-height:1.55; }
    .finding b { color:#f5f1ff; }
    .fix-callout { margin-top:12px; padding:11px 13px; border:1px solid #594373;
      border-radius:10px; background:#211832; color:#e4d7f7; }
    .fix-callout p { margin:0; color:#e4d7f7; }
    .code-viewer { overflow:auto; border:1px solid #493667; border-radius:13px;
      background:#0d0b16; font:12px/1.7 'DM Mono',monospace; }
    .code-row { display:flex; min-width:max-content; color:#eee6ff; white-space:pre; }
    .code-row.flagged { background:#3a1c2a; box-shadow:inset 3px 0 #ff8294; }
    .code-gutter { display:inline-flex; flex:0 0 72px; justify-content:flex-end; gap:9px;
      padding:0 12px 0 8px; border-right:1px solid #302744; color:#8f87a3; user-select:none; }
    .code-marker { width:13px; text-align:center; color:#ff9baa; }
    .code-source { padding:0 14px; }
    .empty { padding:28px; border:1px solid #285d4e; border-radius:16px;
      background:#10251f; text-align:center; }
    .empty h3 { color:#a8f0d4; }
    .empty p { color:#b9b1c9; font-size:13px; }
    .footer { margin-top:48px; padding-top:18px; border-top:1px solid #282236;
      color:#aaa3bd; text-align:center; font:10px 'DM Mono',monospace; letter-spacing:1px; }
    .welcome { margin:26px 0; padding:27px 24px; border:1px dashed #594373;
      border-radius:16px; background:rgba(23,19,38,.78); text-align:center; }
    .welcome-icon { font-size:32px; }
    .welcome h3 { margin:8px 0 5px; color:#f5f1ff; }
    .welcome p { margin:0; color:#c9bfdc; font-size:13px; }
    @media (max-width:640px) {
      .block-container { padding:1.2rem .8rem 2rem; }
      div[data-testid="stHorizontalBlock"] { flex-wrap:wrap; gap:.75rem; }
      div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
        flex:1 1 calc(50% - .75rem) !important; min-width:calc(50% - .75rem) !important;
      }
      .topline { flex-wrap:wrap; gap:8px; font-size:9px; letter-spacing:.8px; }
      .hero { padding:30px 22px; border-radius:18px; }
      .hero > * { max-width:100%; }
      .hero:before { right:20%; font-size:32px; }
      .hero:after { right:3%; top:0; font-size:74px; }
      .hero h1 { font-size:clamp(38px,12vw,54px); }
      .hero p { max-width:100%; font-size:14px; }
      .hero-tag { max-width:100%; font-size:9px; line-height:1.7; }
      .hero-seal { font-size:9px; letter-spacing:1px; }
      .boo-copy { top:24%; font-size:clamp(42px,15vw,80px); }
      .boo-ghost { font-size:clamp(130px,42vw,260px); }
      .boo-severe .boo-ghost { font-size:clamp(190px,54vw,340px); }
      .metric { padding:12px 10px; }
      .metric-value { font-size:25px; }
      .finding { padding:14px 13px; }
      .code-gutter { flex-basis:60px; padding-right:8px; }
    }
    @media (prefers-reduced-motion: reduce) {
      .hero:after { animation:none; }
      .stButton>button,.stDownloadButton>button { transition:none; }
      .stButton>button:hover,.stDownloadButton>button:hover { transform:none; }
      .boo-scare,.boo-scare.boo-severe { animation:boo-static-fade 1.8s linear forwards; background:transparent; }
      .boo-ghost { display:none; animation:none; }
      .boo-copy { top:50%; left:50%; padding:16px 24px; border:1px solid #ffb16e;
        border-radius:14px; background:#211832; animation:none; opacity:1;
        transform:translate(-50%,-50%); text-shadow:0 0 10px #ff9b54,0 0 18px #a879ff; }
    }
    </style>
    ''',
    unsafe_allow_html=True,
)

if hero_image_data_uri:
    safe_hero_image_uri = html.escape(hero_image_data_uri, quote=True)
    st.markdown(
        f'''
        <style>
        .hero {{
          background-image:
            linear-gradient(180deg,transparent 46%,rgba(9,8,17,.32) 76%,#090811 100%),
            linear-gradient(90deg,rgba(9,8,17,.48) 0%,rgba(23,19,38,.44) 54%,rgba(9,8,17,.38) 100%),
            url("{safe_hero_image_uri}");
          background-size:cover;
          background-position:75% 25%;
          background-repeat:no-repeat;
        }}
        </style>
        ''',
        unsafe_allow_html=True,
    )


# --------------------------- FINDING MODEL ---------------------------

def finding(line, kind, severity, engine, message, explanation, fix):
    return {
        "line": line or 1, "type": kind, "severity": severity, "engine": engine,
        "message": message, "explanation": explanation, "fix": fix,
    }


# --------------------------- CUSTOM AST ENGINE ---------------------------

class GhostCodeVisitor(ast.NodeVisitor):
    def __init__(self):
        self.findings = []
        self._train_test_split_aliases: set[str] = {"train_test_split"}

    def visit_ImportFrom(self, node):
        if node.module == "sklearn.model_selection":
            for alias in node.names:
                if alias.name == "train_test_split":
                    if alias.asname is not None:
                        self._train_test_split_aliases.add(alias.asname)
        self.generic_visit(node)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            self.findings.append(finding(
                node.lineno, "Dynamic Execution", "High", "GhostCode AST",
                f"Use of {node.func.id}().",
                "Dynamic execution can run text as Python code. It is especially risky when the text comes from an untrusted source.",
                "Avoid eval() and exec(). Prefer explicit parsing or a safe mapping of allowed operations.",
            ))

        if isinstance(node.func, ast.Attribute) and node.func.attr in {"run", "Popen", "call"}:
            for keyword in node.keywords:
                if keyword.arg == "shell" and isinstance(keyword.value, ast.Constant) and keyword.value.value is True:
                    self.findings.append(finding(
                        node.lineno, "Shell Execution", "High", "GhostCode AST",
                        "A subprocess call uses shell=True.",
                        "Passing untrusted input to a shell command can expose the application to command injection.",
                        "Prefer shell=False and pass the command as a list of arguments. Validate external input.",
                    ))
                    break

        if isinstance(node.func, ast.Name) and node.func.id in self._train_test_split_aliases:
            has_random_state = any(kw.arg == "random_state" for kw in node.keywords)
            has_kwargs_splat = any(kw.arg is None for kw in node.keywords)
            if not has_random_state and not has_kwargs_splat:
                self.findings.append(finding(
                    node.lineno, "Unseeded Randomness", "Medium", "GhostCode AST",
                    "train_test_split() called without random_state.",
                    "Omitting random_state means the train/test split differs between runs. Results become non-reproducible and experiments cannot be reliably compared.",
                    "Pass an explicit integer seed: random_state=42 (or any fixed integer). This ensures the same split is produced every time the code runs.",
                ))
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        if node.type is None:
            self.findings.append(finding(
                node.lineno, "Bare Except", "Medium", "GhostCode AST",
                "An except block catches every exception.",
                "This can hide unexpected errors and make debugging difficult.",
                "Catch specific exceptions such as ValueError, TypeError, or OSError.",
            ))
        elif isinstance(node.type, ast.Name) and node.type.id == "Exception" and node.body:
            if all(isinstance(statement, ast.Pass) for statement in node.body):
                self.findings.append(finding(
                    node.lineno, "Silenced Exception", "Medium", "GhostCode AST",
                    "An except Exception block silently ignores the error.",
                    "Ignoring every exception makes failures difficult to diagnose.",
                    "Log the exception, handle the expected error, or re-raise it when appropriate.",
                ))
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.check_mutable_defaults(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.check_mutable_defaults(node)
        self.generic_visit(node)

    def check_mutable_defaults(self, node):
        defaults = list(node.args.defaults) + [value for value in node.args.kw_defaults if value is not None]
        for default in defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.findings.append(finding(
                    default.lineno, "Mutable Default Argument", "Medium", "GhostCode AST",
                    f"Function '{node.name}' uses a mutable object as a default argument.",
                    "Default argument objects are created once when the function is defined and reused across calls. Values can unintentionally leak between calls.",
                    "Use None as the default, then create a new list, dictionary, or set inside the function.",
                ))


def analyze_with_ast(code):
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return [finding(
            error.lineno, "Syntax Error", "Critical", "Python Parser", error.msg,
            "Python could not parse this source code, so the other analysis rules cannot run reliably.",
            "Check indentation, parentheses, quotation marks, colons, and the indicated line.",
        )]

    visitor = GhostCodeVisitor()
    visitor.visit(tree)

    # Simple structural heuristic, not a complete control-flow analysis.
    for node in ast.walk(tree):
        for attribute in ("body", "orelse", "finalbody"):
            statements = getattr(node, attribute, None)
            if not isinstance(statements, list):
                continue
            terminal_found = False
            for statement in statements:
                if terminal_found:
                    visitor.findings.append(finding(
                        getattr(statement, "lineno", 1), "Potentially Unreachable Code",
                        "Medium", "GhostCode AST",
                        "An instruction follows a return, raise, break, or continue in the same block.",
                        "The earlier statement may end this execution path before the later instruction is reached. This simple structural check may not understand every control-flow situation.",
                        "Review the surrounding control flow. Move the instruction before the terminator or remove it if unnecessary.",
                    ))
                if isinstance(statement, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
                    terminal_found = True
    return visitor.findings


# --------------------------- RUFF ENGINE ---------------------------

RUFF_EXPLANATIONS = {
    "F821": ("This name is used but has not been defined. It may be a spelling mistake or missing declaration.",
             "Check the spelling or define the variable before using it."),
    "F841": ("A local variable receives a value but is never used.",
             "Remove the variable or use it in your program."),
    "F401": ("An imported module or name is not used.",
             "Remove the unnecessary import, or use it if needed."),
    "E722": ("A bare except statement catches every exception.",
             "Catch only the specific exceptions you expect."),
    "E701": ("Multiple statements appear on one line after a colon.",
             "Put the statements on separate lines."),
    "E702": ("Multiple statements appear on one line separated by a semicolon.",
             "Separate the statements onto different lines."),
    "E711": ("A comparison with None uses an equality operator.",
             "Use 'is None' or 'is not None'."),
    "F541": ("An f-string does not contain any replacement fields.",
             "Remove the f prefix or add the intended expression inside braces."),
    "B006": ("A mutable object is used as a function default.",
             "Use None as the default and create the mutable object inside the function."),
}

RUFF_AST_OVERLAP = {"E722", "B006"}


def analyze_with_ruff(code):
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", encoding="utf-8", delete=False) as file:
            file.write(code)
            temporary_path = file.name

        result = subprocess.run(
            [sys.executable, "-m", "ruff", "check", "--isolated", "--no-cache", "--output-format", "json",
             "--select", "E4,E7,E9,F,B", temporary_path],
            capture_output=True, text=True, timeout=20, check=False,
        )
        if result.returncode not in (0, 1):
            raise RuntimeError(result.stderr.strip() or "Ruff could not analyze the file.")

        results = []
        for item in json.loads(result.stdout or "[]"):
            if item.get("code") in RUFF_AST_OVERLAP:
                continue
            code_id = item.get("code", "UNKNOWN")
            explanation, fix = RUFF_EXPLANATIONS.get(
                code_id,
                (item.get("message", "A code-quality issue was detected."),
                 "Review the Ruff rule and adjust the code if the finding applies."),
            )
            results.append(finding(
                item.get("location", {}).get("row", 1), f"Ruff: {code_id}",
                "High" if code_id in {"F821", "E999"} else "Medium",
                "Ruff", item.get("message", "Issue detected."), explanation, fix,
            ))
        return results
    except FileNotFoundError:
        raise RuntimeError("Ruff is not installed in this Python environment. Run: python -m pip install ruff")
    except subprocess.TimeoutExpired:
        raise RuntimeError("Ruff took too long to analyze this file. Try a smaller source file.")
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


def analyze_code(code):
    ast_results = analyze_with_ast(code)
    if any(item["type"] == "Syntax Error" for item in ast_results):
        return ast_results
    try:
        ruff_results = analyze_with_ruff(code)
        st.session_state["ghostcode_ruff_available"] = True
    except (FileNotFoundError, PermissionError, OSError, RuntimeError, json.JSONDecodeError):
        st.session_state["ghostcode_ruff_available"] = False
        st.warning("Ruff could not run. Showing AST results only.")
        return ast_results
    combined = ast_results + ruff_results
    unique = {}
    for item in combined:
        unique.setdefault((item["line"], item["message"]), item)
    return sorted(unique.values(), key=lambda item: (item["line"], item["severity"], item["type"]))


# --------------------------- UI HELPERS ---------------------------

ICONS = {
    "Syntax Error": "🧟", "Dynamic Execution": "💀", "Shell Execution": "🧨",
    "Bare Except": "🕷️", "Silenced Exception": "🫥",
    "Mutable Default Argument": "🧪", "Potentially Unreachable Code": "👻",
    "Unseeded Randomness": "🎲",
}

GHOST_IDENTITIES = {
    "F821": ("The Phantom Variable", "👻"),
    "F841": ("The Forgotten Variable", "🫥"),
    "F401": ("The Unused Import Specter", "📜"),
    "E722": ("The Exception Wraith", "🕷️"),
    "E701": ("The One-Line Poltergeist", "⚡"),
    "E702": ("The Semicolon Specter", "👻"),
    "E711": ("The None Seer", "🔮"),
    "F541": ("The Hollow F-String", "🕯️"),
    "B006": ("The Mutable Mummy", "🧟"),
}


def ghost_identity(item):
    if item["engine"] == "Ruff":
        code_id = item["type"].partition(": ")[2]
        return GHOST_IDENTITIES.get(code_id, (item["type"], "🦇"))
    return item["type"], ICONS.get(item["type"], "👻")


def code_viewer_html(source, results):
    flagged_lines = {item["line"] for item in results}
    rows = []
    for line_number, line in enumerate(source.split("\n"), start=1):
        flagged = line_number in flagged_lines
        row_class = "code-row flagged" if flagged else "code-row"
        marker = "👻" if flagged else ""
        rows.append(
            f'<div class="{html.escape(row_class)}">'
            f'<span class="code-gutter"><span>{html.escape(str(line_number))}</span>'
            f'<span class="code-marker">{html.escape(marker)}</span></span>'
            f'<span class="code-source">{html.escape(line)}</span></div>'
        )
    return '<div class="code-viewer">' + "".join(rows) + "</div>"


def report_text(results, source):
    output = [
        "GHOSTCODE — INVESTIGATION REPORT", "=" * 52,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "Engines: GhostCode AST + Ruff",
        "Mode: Static analysis; submitted code is not executed.",
        f"Total findings: {len(results)}", "",
    ]
    for item in results:
        output.extend([
            f"{item['type']} — line {item['line']}",
            f"Severity: {item['severity']}", f"Engine: {item['engine']}",
            f"Finding: {item['message']}", f"Why it matters: {item['explanation']}",
            f"Suggested fix: {item['fix']}", "-" * 52,
        ])
    output.extend(["", "SUBMITTED SOURCE CODE", "=" * 52, source])
    return "\n".join(output)


# --------------------------- HEADER ---------------------------

st.markdown(
    '''
    <div class="topline">
      <span>🦇 GHOSTCODE / HAUNTED INVESTIGATION TERMINAL</span>
      <span>🕯️ SCANNER READY</span>
    </div>
    <div class="hero">
      <div class="hero-seal">☠ Haunted Code Detective</div>
      <div class="eyebrow">Python static analysis · Code quality · Security signals</div>
      <h1>Ghost<span>Code</span> 👻</h1>
      <p>Your code is hiding something in the haunted halls of Python. We track suspicious patterns, reveal why they matter, and help you banish them.</p>
      <div class="hero-tag">🕸️ CUSTOM AST RULES &nbsp; + &nbsp; RUFF ENGINE &nbsp; · &nbsp; NO CODE EXECUTION</div>
    </div>
    ''',
    unsafe_allow_html=True,
)

st.markdown('<div class="kicker">01 / LOAD YOUR SOURCE</div>', unsafe_allow_html=True)
st.markdown('<div class="section-title">Open an investigation</div>', unsafe_allow_html=True)
st.markdown('<div class="subtle">Paste Python code or load a test sample to see what the scanner can find.</div>', unsafe_allow_html=True)

SAMPLES = {
    "Start with an empty editor": "",
    "Unused variable + undefined name": '''def calculate_average(numbers):
    total = 0
    for number in numbers:
        total += number
    average = total / len(numbers)
    unused_variable = 100
    return averag
''',
    "Security patterns": '''import subprocess

def run_user_command(user_input):
    result = subprocess.run(user_input, shell=True)
    return result

def calculate(expression):
    return eval(expression)
''',
    "Mutable default + broad exception": '''def add_item(item, items=[]):
    try:
        items.append(item)
        return items
    except:
        pass
''',
    "Clean example": '''def calculate_average(numbers):
    if not numbers:
        return 0
    total = sum(numbers)
    return total / len(numbers)
''',
}

if "ghostcode_editor" not in st.session_state:
    st.session_state.ghostcode_editor = ""
if "ghostcode_findings" not in st.session_state:
    st.session_state.ghostcode_findings = None
if "ghostcode_last_code" not in st.session_state:
    st.session_state.ghostcode_last_code = ""
if "ghostcode_scan_count" not in st.session_state:
    st.session_state.ghostcode_scan_count = 0
if "ghostcode_boo_shown_for_scan" not in st.session_state:
    st.session_state.ghostcode_boo_shown_for_scan = 0
if "ghostcode_scan_had_findings" not in st.session_state:
    st.session_state.ghostcode_scan_had_findings = False
if "ghostcode_ruff_available" not in st.session_state:
    st.session_state["ghostcode_ruff_available"] = None

load_col, status_col = st.columns([1.5, 1], gap="large")
with load_col:
    sample_display_names = {
        "Start with an empty editor": "A blank grave (empty editor)",
        "Unused variable + undefined name": "The Cursed Calculator",
        "Security patterns": "The Haunted Shell",
        "Mutable default + broad exception": "The Mutable Poltergeist",
        "Clean example": "The Innocent Soul (clean code)",
    }
    sample_name = st.selectbox(
        "Quick test samples",
        list(SAMPLES.keys()),
        format_func=lambda sample_key: sample_display_names.get(sample_key, sample_key),
        key="sample_choice",
    )
    if st.button("Load selected sample", use_container_width=True):
        st.session_state.ghostcode_editor = SAMPLES[sample_name]
        st.session_state.ghostcode_findings = None
        st.session_state.ghostcode_last_code = ""
        st.rerun()
ruff_avail = st.session_state.get("ghostcode_ruff_available", None)
if ruff_avail is None:
    ruff_status_text, ruff_status_class = "CHECKING", "ready"
elif ruff_avail:
    ruff_status_text, ruff_status_class = "READY", "ready"
else:
    ruff_status_text, ruff_status_class = "UNAVAILABLE", "unavailable"
with status_col:
    st.markdown(
        f'''
        <div class="scanner">
          <div class="scanner-title">🕯️ HAUNTED SCANNER STATUS</div>
          <div class="engine"><span>Custom AST rules</span><span class="ready">● READY</span></div>
          <div class="engine"><span>Ruff lint engine</span><span class="{html.escape(ruff_status_class)}">● {html.escape(ruff_status_text)}</span></div>
          <div class="engine"><span>Submitted code execution</span><span class="ready">● DISABLED</span></div>
          <div class="safe">🔒 GhostCode parses and analyzes the submitted source. It does not run the submitted Python program.</div>
        </div>
        ''',
        unsafe_allow_html=True,
    )

st.markdown(
    '''
    <div class="editor-terminal">
      <span class="terminal-dots" aria-hidden="true">
        <span class="terminal-dot violet"></span>
        <span class="terminal-dot orange"></span>
        <span class="terminal-dot green"></span>
      </span>
      <span class="terminal-label">haunted_script.py</span>
    </div>
    ''',
    unsafe_allow_html=True,
)
code = st.text_area("Python source code", key="ghostcode_editor", height=340,
                    label_visibility="collapsed",
                    placeholder="Paste your Python code here... if you dare")

scan_col, clear_col, scare_col = st.columns([3, 1, 1.25])
with scan_col:
    scan = st.button("👻  HUNT THE GHOSTS", use_container_width=True)
with clear_col:
    clear = st.button("Clear results", use_container_width=True)
with scare_col:
    jump_scares = st.toggle("Jump scares", value=True, key="ghostcode_jump_scares")

if clear:
    st.session_state.ghostcode_findings = None
    st.session_state.ghostcode_last_code = ""
    st.rerun()

if scan:
    st.session_state.ghostcode_scan_count += 1
    st.session_state.ghostcode_scan_had_findings = False
    spinner_message = random.choice(SCAN_SPINNER_MESSAGES)
    if not code.strip():
        st.warning("Paste some Python code first, then launch the scan.")
    else:
        try:
            with st.spinner(spinner_message):
                st.session_state.ghostcode_findings = analyze_code(code)
                st.session_state.ghostcode_last_code = code
                st.session_state.ghostcode_scan_had_findings = bool(st.session_state.ghostcode_findings)
        except Exception as error:
            st.session_state.ghostcode_findings = None
            st.error(f"Analysis could not be completed: {error}")


# --------------------------- RESULTS ---------------------------

results = st.session_state.ghostcode_findings
scan_count = st.session_state.ghostcode_scan_count
if scan_count > st.session_state.ghostcode_boo_shown_for_scan:
    should_scare = (
        jump_scares
        and st.session_state.ghostcode_scan_had_findings
        and bool(results)
    )
    st.session_state.ghostcode_boo_shown_for_scan = scan_count
    if should_scare:
        scare_class = (
            "boo-severe"
            if any(item["severity"] in {"Critical", "High"} for item in results)
            else "boo-gentle"
        )
        scan_token = html.escape(str(scan_count))
        st.markdown(
            f'<div id="boo-scare-{scan_token}" '
            f'class="boo-scare boo-scare-scan-{scan_token} {html.escape(scare_class)}" '
            'role="status" aria-label="Boo! The scan found issues.">'
            '<div class="boo-ghost" aria-hidden="true">👻</div>'
            '<div class="boo-copy">Boo!!</div>'
            '</div>',
            unsafe_allow_html=True,
        )

if results is not None:
    st.divider()
    st.markdown('<div class="kicker">02 / EVIDENCE</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Investigation report</div>', unsafe_allow_html=True)
    st.markdown('<div class="subtle">Findings are signals to review, not proof that the program will fail.</div>', unsafe_allow_html=True)

    counts = {
        "TOTAL FINDINGS": len(results),
        "CRITICAL": sum(x["severity"] == "Critical" for x in results),
        "HIGH": sum(x["severity"] == "High" for x in results),
        "MEDIUM": sum(x["severity"] == "Medium" for x in results),
    }
    if counts["CRITICAL"]:
        haunting_level, haunting_class = "Cursed", "cursed"
    elif counts["HIGH"] or counts["TOTAL FINDINGS"] >= 3:
        haunting_level, haunting_class = "Haunted", "haunted"
    elif counts["MEDIUM"]:
        haunting_level, haunting_class = "Lightly haunted", "light"
    else:
        haunting_level, haunting_class = "Clean", "clean"
    st.markdown(
        f'<div class="haunting {html.escape(haunting_class)}"><span class="haunting-dot" '
        f'style="background:currentColor"></span>Haunting level: '
        f'{html.escape(haunting_level)}</div>',
        unsafe_allow_html=True,
    )
    hints = ["All detected signals", "Syntax blockers", "Important risks", "Quality warnings"]
    cols = st.columns(4)
    for col, (label, value), hint in zip(cols, counts.items(), hints):
        with col:
            st.markdown(
                f'<div class="metric"><div class="metric-label">{html.escape(label)}</div>'
                f'<div class="metric-value">{html.escape(str(value))}</div>'
                f'<div class="metric-hint">{html.escape(hint)}</div></div>',
                unsafe_allow_html=True,
            )

    if results:
        st.markdown(
            f'<div class="banner">👻 {html.escape(str(len(results)))} finding(s) detected. '
            'Review the evidence below and decide which fixes apply.</div>',
            unsafe_allow_html=True,
        )
        filter_col, engine_col = st.columns(2)
        with filter_col:
            severity_filter = st.multiselect("Filter by severity", ["Critical", "High", "Medium"],
                                             default=["Critical", "High", "Medium"])
        with engine_col:
            engine_filter = st.multiselect("Filter by engine", ["GhostCode AST", "Python Parser", "Ruff"],
                                           default=["GhostCode AST", "Python Parser", "Ruff"])

        visible = [x for x in results if x["severity"] in severity_filter and x["engine"] in engine_filter]
        st.caption(f"Showing {len(visible)} of {len(results)} findings")

        for item in visible:
            ghost_name, icon = ghost_identity(item)
            severity_css = {"Critical": "critical", "High": "high", "Medium": "medium"}[item["severity"]]
            border_css = {"Critical": "critical-border", "High": "high-border",
                          "Medium": "medium-border"}[item["severity"]]
            st.markdown(
                f'''
                <div class="finding {html.escape(border_css)}">
                  <div class="finding-head">
                    <span class="ghost-badge">{html.escape(icon)}</span>
                    <span>{html.escape(ghost_name)}</span>
                    <span class="line-chip">LINE {html.escape(str(item["line"]))}</span>
                    <span class="meta">{html.escape(item["type"])} · {html.escape(item["engine"])}</span>
                    <span class="pill {html.escape(severity_css)}">{html.escape(item["severity"].upper())}</span>
                  </div>
                  <p><b>What we found</b> — {html.escape(item["message"])}</p>
                  <p><b>Why it matters</b> — {html.escape(item["explanation"])}</p>
                  <div class="fix-callout"><p><b>Suggested fix</b> — {html.escape(item["fix"])}</p></div>
                </div>
                ''',
                unsafe_allow_html=True,
            )

        st.download_button(
            "📥 Download full investigation report",
            data=report_text(results, st.session_state.ghostcode_last_code),
            file_name="ghostcode_investigation_report.txt",
            mime="text/plain",
            use_container_width=True,
        )
    else:
        st.markdown(
            '''
            <div class="empty">
              <div style="font-size:38px">✨👻✨</div>
              <h3>No findings from the current rules</h3>
              <p>That is a good sign. It does not prove the program is bug-free; these checks simply found nothing to report.</p>
            </div>
            ''',
            unsafe_allow_html=True,
        )

    with st.expander("View submitted source code"):
        st.markdown(
            code_viewer_html(st.session_state.ghostcode_last_code, results),
            unsafe_allow_html=True,
        )
else:
    st.markdown(
        '''
        <div class="welcome">
          <div class="welcome-icon">🕯️ 👻 🕯️</div>
          <h3>Your investigation starts here</h3>
          <p>Load one of the samples above or paste Python code into the editor, then hunt for the ghosts.</p>
        </div>
        ''',
        unsafe_allow_html=True,
    )


# --------------------------- FOOTER ---------------------------

st.markdown(
    '''
    <div class="footer">
      GHOSTCODE © 2026 · SEE THE BUGS BEFORE THEY HAUNT YOU<br><br>
      CUSTOM AST ANALYSIS + RUFF · STATIC PYTHON ANALYSIS
    </div>
    ''',
    unsafe_allow_html=True,
)



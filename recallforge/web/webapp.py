"""RecallForge Flask demo app - dependency-light (Flask + stdlib only).

Same pipeline as the Gradio app, served as server-rendered pages so it can run
anywhere (PythonAnywhere free tier included). Set APP_ROOT_URL_PREFIX if the
app is mounted under a sub-path (e.g. /recallforge/).
"""
from __future__ import annotations

import os
import secrets

from flask import Flask, redirect, render_template_string, request

from ..core import orchestrator
from ..core.models import SessionState

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", secrets.token_hex(16))

SESSIONS: dict[str, SessionState] = {}

BASE = os.path.join(os.path.dirname(__file__), "templates")
with open(os.path.join(BASE, "layout.html"), encoding="utf-8") as fh:
    LAYOUT = fh.read()

_CSS = """
:root{--ink:#0f172a;--sub:#475569;--line:#e2e8f0;--accent:#4f46e5;--ok:#16a34a;--bad:#dc2626}
*{box-sizing:border-box}body{margin:0;font-family:ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;color:var(--ink);background:#f8fafc}
header{background:#fff;border-bottom:1px solid var(--line);padding:14px 24px;display:flex;align-items:center;gap:10px}
header .logo{font-weight:800;font-size:20px;letter-spacing:-.02em}header .logo span{color:var(--accent)}
header .tag{color:var(--sub);font-size:13px}
main{max-width:860px;margin:0 auto;padding:28px 20px 60px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:22px;margin-bottom:18px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:18px;margin:0 0 12px}
p.sub{color:var(--sub);margin:0 0 18px}
textarea{width:100%;min-height:180px;border:1px solid var(--line);border-radius:8px;padding:12px;font:14px/1.5 inherit;resize:vertical}
button{background:var(--accent);color:#fff;border:0;border-radius:8px;padding:10px 20px;font-weight:600;font-size:15px;cursor:pointer}
.pill{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;border-radius:99px;padding:3px 10px;background:#eef2ff;color:var(--accent);margin-right:6px}
.pill.gray{background:#f1f5f9;color:var(--sub)}
.concept{padding:10px 0;border-bottom:1px solid var(--line)}
.concept:last-child{border-bottom:0}
.concept b{display:block;font-size:15px}
.concept small{color:var(--sub)}
.q{margin-bottom:22px}
.q .stem{font-weight:600;margin-bottom:8px}
.opt{padding:8px 12px;border:1px solid var(--line);border-radius:8px;margin-bottom:6px}
.opt:hover{border-color:var(--accent)}
.opt label{display:flex;gap:10px;align-items:flex-start;font-size:14px}
.pill.correct{background:#f0fdf4;color:var(--ok)}
.pill.wrong{background:#fef2f2;color:var(--bad)}
.expl{font-size:13px;color:var(--sub);margin:4px 0 0 30px}
.score{font-size:40px;font-weight:800}
.bar{height:8px;border-radius:99px;background:#eef2ff;overflow:hidden;margin:10px 0 22px}
.bar i{display:block;height:100%;background:var(--accent)}
.trace{font-family:ui-monospace,Menlo,monospace;font-size:12.5px;line-height:1.7;border-left:3px solid var(--line);padding-left:14px;color:var(--sub)}
.trace b{color:var(--ink)}
.plan li{margin-bottom:10px;font-size:14px}
.footer{color:var(--sub);font-size:12px;text-align:center;margin-top:28px}
a{color:var(--accent)}
"""


def _page(title: str, body: str, prefix: str = "") -> str:
    return render_template_string(LAYOUT, title=title, body=body, css=_CSS, prefix=prefix)


def _token() -> str:
    tok = request.cookies.get("rf_session", "")
    if tok and tok in SESSIONS:
        return tok
    return secrets.token_urlsafe(12)


def _set_token(resp, tok: str):
    resp.set_cookie("rf_session", tok, httponly=True, samesite="Lax")
    return resp


def _prefix() -> str:
    return os.environ.get("APP_ROOT_URL_PREFIX", "").rstrip("/")


@app.route("/")
def home():
    prefix = _prefix()
    tok = _token()
    body = f"""
  <div class="card">
    <h1>Paste your syllabus. Get a study system.</h1>
    <p class="sub">RecallForge reads the syllabus, quizzes you on recall, grades your
    free-form answers against a rubric, teaches every miss, and plans the next session.</p>
    <form method="post" action="{prefix}/build">
      <textarea name="syllabus" placeholder="e.g. Week 1-2: Enzymes - kinetics, inhibition, allosteric regulation. Week 2: Glycolysis and the TCA cycle..."></textarea>
      <p><button type="submit">Build my plan →</button></p>
    </form>
  </div>
  <div class="card">
    <h2>How the agents work</h2>
    <div class="trace">
      <b>CurriculumAgent</b> — parses the syllabus into weighted concepts and prerequisites<br>
      <b>QuizAgent</b> — writes MCQs per concept, distractors with explanations<br>
      <b>GraderAgent</b> — grades your recall answers against a rubric, flags truncated answers<br>
      <b>TutorAgent</b> — writes a teaching block for every miss (why + memory hook + drill)<br>
      <b>PlannerAgent</b> — ranks what to study next by mastery weight
    </div>
  </div>"""
    resp = app.response_class(_page("RecallForge", body, prefix))
    return _set_token(resp, tok)


@app.route("/build", methods=["POST"])
def build():
    prefix = _prefix()
    syllabus = (request.form.get("syllabus") or "").strip()
    if len(syllabus) < 40:
        return redirect(prefix + "/")
    tok = _token()
    state = orchestrator.build_session(syllabus)
    SESSIONS[tok] = state
    rows = []
    for i, q in enumerate(state.quiz):
        opts = []
        for j, o in enumerate(q.options):
            opts.append(
                f'<div class="opt"><label><input type="radio" name="q{i}" value="{"ABCD"[j]}" required> {o.text}</label></div>'
            )
        rows.append(f'<div class="q"><div class="stem">{i + 1}. {q.stem}</div>{"".join(opts)}<small style="color:var(--sub)">concept: {q.concept} · difficulty: {q.difficulty}</small></div>')
    body = f"""
  <div class="card">
    <span class="pill">curriculum</span><span class="pill gray">quizagent</span>
    <h2>{state.curriculum.title}</h2>
    <p class="sub">{len(state.curriculum.concepts)} concepts extracted · {len(state.quiz)} MCQs written</p>
    {''.join(f'<div class="concept"><b>{c.name}</b><small>{c.summary}</small></div>' for c in state.curriculum.concepts)}
  </div>
  <div class="card">
    <h2>Answer the quiz</h2>
    <form method="post" action="{prefix}/grade">{''.join(rows)}
      <p><button type="submit">Submit answers</button> <a style="padding:9px 16px;border:1px solid var(--accent);border-radius:8px;text-decoration:none" href="{prefix}/recall">Free-recall practice →</a></p>
    </form>
  </div>"""
    resp = app.response_class(_page("RecallForge", body, prefix))
    return _set_token(resp, tok)


@app.route("/recall")
def recall():
    prefix = _prefix()
    tok = _token()
    state = SESSIONS.get(tok)
    if not state or not state.quiz:
        return redirect(prefix + "/")
    rows = [
        f'<div class="q"><div class="stem">{q.stem}</div>'
        f'<textarea name="a{i}" style="min-height:90px" placeholder="Write what you remember, without looking back..."></textarea></div>'
        for i, q in enumerate(state.quiz)
    ]
    body = f"""
  <div class="card">
    <span class="pill">free recall</span><span class="pill gray">graderagent</span>
    <h2>Write your recall answers</h2>
    <p class="sub">The GraderAgent scores these against a rubric and flags truncated answers.</p>
    <form method="post" action="{prefix}/grade_recall">{''.join(rows)}
      <p><button type="submit">Submit for grading</button></p>
    </form>
  </div>"""
    resp = app.response_class(_page("RecallForge", body, prefix))
    return _set_token(resp, tok)


@app.route("/grade", methods=["POST"])
def grade():
    prefix = _prefix()
    tok = _token()
    state = SESSIONS.get(tok)
    if not state or not state.quiz:
        return redirect(prefix + "/")
    mcq_answers = {}
    for i in range(len(state.quiz)):
        mcq_answers[str(i)] = request.form.get(f"q{i}", "")
    state.answers = dict(mcq_answers)
    SESSIONS[tok] = state
    return redirect(prefix + "/recall")


@app.route("/grade_recall", methods=["POST"])
def grade_recall():
    prefix = _prefix()
    tok = _token()
    state = SESSIONS.get(tok)
    if not state or not state.quiz:
        return redirect(prefix + "/")
    recalls = {str(i): request.form.get(f"a{i}", "") for i in range(len(state.quiz))}
    orchestrator.grade_session(state, state.answers, recalls)
    SESSIONS[tok] = state
    pct = int(100 * sum(g.score for g in state.recall_grades) / max(1, len(state.recall_grades)))
    rows = []
    for i, (q, g) in enumerate(zip(state.quiz, state.recall_grades)):
        status = "covered" if g.score >= 0.6 else ("truncated answer" if g.truncated_answer else "missed")
        cls = "correct" if g.score >= 0.6 else "wrong"
        rubric = "".join(
            f'<p class="expl">{"✓" if p.covered else "✗"} {p.point}</p>' for p in g.rubric
        )
        rows.append(f'<div class="q"><div class="stem">{i + 1}. {q.stem} <span class="pill {cls}">{int(g.score * 100)}% · {status}</span></div>{rubric}</div>')
    teaching = "".join(
        f'<div class="concept"><b>{b.concept}</b><small><b>Correct answer:</b> {b.correct_answer}<br>'
        f'<b>Why:</b> {b.why}<br><b>Memory hook:</b> {b.memory_hook}<br><b>Drill:</b> {b.drill_question}</small></div>'
        for b in state.teaching_blocks
    )
    plan_items = "".join(
        f"<li><b>{i.concept}</b> (priority {i.priority}) — {i.reason}</li>" for i in state.plan.items
    )
    trace_rows = "".join(
        f"<div><b>{e.agent}</b> · {e.action} — {e.detail}</div>" for e in state.trace
    )
    body = f"""
  <div class="card">
    <span class="pill">graded</span><span class="pill gray">tutoragent</span><span class="pill gray">planneragent</span>
    <h2>Results</h2>
    <div class="score">{pct}%</div>
    <div class="bar"><i style="width:{pct}%"></i></div>
    {''.join(rows)}
  </div>
  <div class="card"><h2>Teaching blocks for every miss</h2>{teaching or '<p class="sub">Nothing missed - strong recall.</p>'}</div>
  <div class="card"><h2>Next-session plan</h2><ul class="plan">{plan_items}</ul></div>
  <div class="card"><h2>Agent trace</h2><div class="trace">{trace_rows}</div></div>
  <p class="footer">RecallForge · multi-agent recall-first study coach · demo runs in deterministic mode when no LLM key is configured</p>"""
    resp = app.response_class(_page("Results - RecallForge", body, prefix))
    return _set_token(resp, tok)

@app.route("/debug_llm")
def _debug_llm():
    import os, time, urllib.request, urllib.error
    from ..core import llm as _llm
    import inspect
    src_file = inspect.getsourcefile(_llm)
    src_txt = open(src_file).read()
    info = {"llm_file": src_file, "has_generic_chain": "LLM_BASE_URL" in src_txt,
            "env_base": os.environ.get("LLM_BASE_URL"),
            "env_models": os.environ.get("LLM_MODELS"),
            "env_key_set": bool(os.environ.get("LLM_API_KEY"))}
    targets = [
        ("gonka", "https://api.gonkarouter.io/v1"),
        ("openrouter", "https://openrouter.ai/api/v1/models"),
        ("hf_router", "https://router.huggingface.co/v1/models"),
        ("groq", "https://api.groq.com/openai/v1/models"),
        ("cerebras", "https://api.cerebras.ai/v1/models"),
        ("openai", "https://api.openai.com/v1/models"),
        ("gemini", "https://generativelanguage.googleapis.com/v1beta/models"),
        ("deepseek", "https://api.deepseek.com/models"),
        ("mistral", "https://api.mistral.ai/v1/models"),
        ("together", "https://api.together.xyz/v1/models"),
        ("xai", "https://api.x.ai/v1/models"),
    ]
    proxy_op = urllib.request.build_opener(urllib.request.ProxyHandler({'http': 'http://proxy.server:3128', 'https': 'http://proxy.server:3128'}))
    direct_op = urllib.request.build_opener()
    matrix = []
    for name, url in targets:
        for label, op in (("px", proxy_op), ("dx", direct_op)):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "recallforge-demo/1.0"})
                with op.open(req, timeout=8) as resp:
                    matrix.append(f"{name}:{label} {resp.status}")
            except urllib.error.HTTPError as exc:
                matrix.append(f"{name}:{label} HTTP {exc.code}")
            except Exception as exc:
                matrix.append(f"{name}:{label} {type(exc).__name__}: {str(exc)[:60]}")
    info["matrix"] = matrix
    return _page("debug", f"<pre>{info}</pre>")


"""RecallForge - a multi-agent exam-prep coach (Zyrelyx Global AI Hackathon entry).

UI entry point. The pipeline lives in recallforge.core.orchestrator; this module
only wires it to a Gradio interface and renders the visible agent trace.
"""
from __future__ import annotations

import os

import gradio as gr

from recallforge.core import orchestrator
from recallforge.core.models import SessionState

MAX_SLOTS = 6

INTRO = """## RecallForge
Paste a syllabus or topic list. Five agents take over:
**Curriculum** parses it into a weighted concept graph, **Quizmaster** writes
exam-style MCQs with an explanation for every option, the **Recall Grader**
scores your written answers and flags truncated answers, the **Tutor** builds a
teaching block for every miss, and the **Planner** ranks what to study next.
The agent trace on the right shows every step live."""


def _format_quiz(state: SessionState):
    letters = ["A", "B", "C", "D"]
    quizzes, recalls, vis = [], [], []
    for i in range(MAX_SLOTS):
        if i < len(state.quiz):
            q = state.quiz[i]
            choices = [f"{letters[j]}) {o.text}" for j, o in enumerate(q.options)]
            quizzes.append(gr.Radio(label=f"Q{i+1} [{q.concept}] {q.stem}", choices=choices,
                                    type="index", visible=True))
            recalls.append(gr.Textbox(label=f"Free recall: {q.concept}", lines=2, visible=True))
        else:
            quizzes.append(gr.Radio(visible=False))
            recalls.append(gr.Textbox(visible=False))
    return quizzes + recalls


def _build(syllabus: str):
    syllabus = (syllabus or "").strip()
    if not syllabus:
        raise gr.Error("Paste a syllabus or topic list first.")
    state = orchestrator.build_session(syllabus)
    return [state] + _format_quiz(state)


def _grade(state: SessionState, *slot_values):
    answers: dict[str, str] = {}
    recalls: dict[str, str] = {}
    for i in range(MAX_SLOTS):
        radio, recall = slot_values[2 * i], slot_values[2 * i + 1]
        if i < len(state.quiz):
            if radio is not None:
                answers[str(i)] = "ABCD"[int(radio)]
            if recall and str(recall).strip():
                recalls[state.quiz[i].concept] = str(recall)
    state = orchestrator.grade_session(state, answers, recalls)

    trace = "\n".join(f"[{e.at[11:16]}] {e.agent}: {e.action} - {e.detail}" for e in state.trace)
    blocks_md = "\n\n".join(
        f"**{b.concept}**\n- Correct: {b.correct_answer}\n- Why: {b.why}\n"
        f"- Memory hook: {b.memory_hook}\n- Drill: {b.drill_question}"
        for b in state.teaching_blocks
    ) or "Nothing missed this round."
    plan_md = "\n".join(
        f"{it.priority} | **{it.concept}** - {it.reason}" for it in (state.plan.items if state.plan else [])
    )
    flagged = "\n".join(
        f"- {g.question}: answer covered {g.score:.0%}" + (" (truncated - finish your thoughts)" if g.truncated_answer else "")
        for g in state.recall_grades
    ) or "No free-recall answers graded."
    return state, blocks_md, plan_md, flagged, trace


with gr.Blocks(title="RecallForge", theme=gr.themes.Soft()) as demo:
    gr.Markdown(INTRO)
    state_store = gr.State(None)
    with gr.Row():
        syllabus = gr.Textbox(label="Syllabus / topic list", lines=4,
                              placeholder="e.g. Photosynthesis: light reactions; Calvin cycle; C4 pathway; photorespiration")
        with gr.Column(scale=1):
            trace = gr.Textbox(label="Agent trace", lines=10, interactive=False)
            status = gr.Markdown("Provider: free OpenRouter models with deterministic fallback. Set OPENROUTER_API_KEY to go live.")
    build_btn = gr.Button("1. Build session", variant="primary")
    slots: list = []
    for i in range(MAX_SLOTS):
        slots.append(gr.Radio(label=f"Q{i+1}", choices=[], visible=False, type="index"))
    for i in range(MAX_SLOTS):
        slots.append(gr.Textbox(label=f"Recall {i+1}", visible=False, lines=2))
    grade_btn = gr.Button("2. Grade session", variant="primary", visible=False)
    with gr.Row():
        with gr.Column():
            gr.Markdown("### Teaching blocks")
            blocks_md = gr.Markdown()
            gr.Markdown("### Truncation flags")
            flagged_md = gr.Markdown()
        with gr.Column():
            gr.Markdown("### Next-session plan")
            plan_md = gr.Markdown()
    build_btn.click(_build, inputs=[syllabus],
                    outputs=[state_store] + slots + [grade_btn])
    grade_btn.click(_grade, inputs=[state_store] + slots,
                    outputs=[state_store, blocks_md, plan_md, flagged_md, trace])

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))

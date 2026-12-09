import json
import os
import streamlit as st
from studybudd.pipeline import analyze
from studybudd.store import Store
from studybudd.llm import Gemini, LLMError
from studybudd.trace import Trace
from studybudd.transcribe import transcribe
from studybudd.docs import DocStore, ingest_folder
from studybudd.limits import assignment_key, allowed_level, blocked_reason, normalize_student, disabled as limits_disabled

st.set_page_config(page_title="StudyBudd.ai", page_icon="📚")
bank = json.load(open("data/problems.json"))
store = Store("studybudd.db")
docs = DocStore("studybudd.db")
st.title("StudyBudd.ai")
st.caption("Checks the work, finds the first wrong step where a tool can verify it, and hints without giving answers.")

student = normalize_student(st.sidebar.text_input("Student name", "nishant"))
import time as _time
if "default_session" not in st.session_state:
    st.session_state["default_session"] = "s-" + _time.strftime("%m%d-%H%M")  # a new visit is a new session, so repeats across visits count as recurring
session = st.sidebar.text_input("Session id", st.session_state["default_session"])
use_llm = st.sidebar.checkbox("Use Gemini agent", value=True)
level = st.sidebar.slider("Hint level", 1, 3, 1)
llm = None
if use_llm:
    try:
        llm = Gemini()
    except LLMError as e:
        st.sidebar.warning(f"{e}. Running the fixed pipeline.")

st.sidebar.subheader("Class materials")
course = st.sidebar.text_input("Course", "CSCI 353")
use_docs = st.sidebar.checkbox("Use my class materials", value=True)
ups = st.sidebar.file_uploader("Add lectures / notes (PDF, txt, md)", type=["pdf", "txt", "md"], accept_multiple_files=True)
if ups and st.sidebar.button("Add to course"):
    for f in ups:
        try:
            st.sidebar.success(f"{f.name}: {docs.add_document(course, f.name, f.getvalue())} slides/pages indexed")
        except Exception as e:
            st.sidebar.error(str(e))
if os.path.isdir("docs/lectures") and st.sidebar.button("Load docs/lectures folder"):
    with st.spinner("Indexing..."):
        try:
            st.sidebar.success(f"{ingest_folder(docs, course, 'docs/lectures')} slides/pages indexed")
        except Exception as e:
            st.sidebar.error(str(e))
mine = docs.list_documents(course)
st.sidebar.caption(f"{len(mine)} document(s), {sum(d['passages'] for d in mine)} slides/pages in {course}")
if mine:
    with st.sidebar.expander("Documents"):
        for d in mine:
            c1, c2 = st.columns([4, 1])
            c1.write(f"{d['name']} ({d['passages']})")
            if c2.button("x", key="del_" + d["name"]):
                docs.delete_document(course, d["name"])
                st.rerun()

st.sidebar.subheader("Practice for you")
for p in store.recommend(student, bank):
    st.sidebar.write(f"• {p['title']} ({p['id']})")
st.sidebar.subheader("Recurring mistakes")
for kind, n, sess in store.weak_spots(student)[:5]:
    st.sidebar.write(f"{kind}: {n}x in {sess} session(s)")

choice = st.selectbox("Assignment", ["Custom"] + [f"{p['id']}: {p['title']}" for p in bank])
default = "" if choice == "Custom" else next(p for p in bank if choice.startswith(p["id"] + ":"))["text"]
problem = st.text_area("Assignment text (include edges like 'u-v 2' and 'source: u' for a checkable graph)", default, height=200,
                       disabled=(choice != "Custom"), help="Bank problems are read-only. For Custom, results are verified against the graph typed here.")
need_fwd = st.checkbox("Assignment asks for a forwarding table", value=True)
st.session_state.setdefault("work_text", "")
photo = st.file_uploader("Or upload a photo of your handwritten work", type=["png", "jpg", "jpeg"])
if photo is not None and st.button("Transcribe photo"):
    if llm is None:
        st.error("Photo transcription needs the Gemini key (see sidebar).")
    else:
        try:
            tr = transcribe(llm, photo.getvalue(), photo.type or "image/png", Trace())
            st.session_state["work_text"] = tr["text"]
            st.session_state["unc"] = tr["uncertain"]
        except LLMError as e:
            st.error(f"Could not transcribe: {e}")
if st.session_state.get("unc"):
    st.warning("I was not sure about these. Please check them in the box below before continuing:")
    for u in st.session_state["unc"]:
        st.write(f"• {u.get('where','?')}: read as `{u.get('read_as','')}`, could be {', '.join(map(str, u.get('could_be', [])))}")
work = st.text_area("Your work. If you uploaded a photo, this is what I read: fix anything wrong, then check.", key="work_text", height=240)

def show_sources(hits):
    for h in hits:
        with st.expander(f"📖 From your materials: {h['cite']}  ({h['title']})"):
            st.text(h["excerpt"])


confirmed = True
if st.session_state.get("unc"):
    confirmed = st.checkbox("I checked the flagged cells above and the text matches my page", key="confirm_unc")
clicked = st.button("Check my work")
if clicked and not confirmed:
    st.error("Please check the flagged cells and tick the box first.")
if clicked and confirmed and problem.strip() and work.strip():
    pid = "custom" if choice == "Custom" else choice.split(":")[0]
    akey = assignment_key(problem)
    mine, anyone = store.attempts(student, akey)
    why_blocked = None if limits_disabled() else blocked_reason(mine, anyone)
    if why_blocked:
        st.warning(why_blocked)
        st.stop()
    level_used = level if limits_disabled() else allowed_level(level, mine)
    if level_used < level:
        st.info(f"Hint level {level} unlocks after more attempts. Showing level {level_used}.")
    store.record_attempt(student, akey)
    r = analyze(problem, work, student, session, need_fwd, llm, store, pid, Trace(), level_used, docs if use_docs else None, course)
    st.subheader("Result")
    labels = {"valid": "✅ Verified correct", "error": "❌ Verified: a step is wrong", "incomplete": "⚠️ Verified so far, but something is missing",
              "cannot_verify": "❓ Cannot verify with a tool"}
    head = labels.get(r["verdict"], r["verdict"])
    if r["verdict"] == "cannot_verify" and (r.get("tool_notes") or r.get("verified_ok")):
        head = "✅ Parts verified by a tool (the rest is not checked)"
    st.write(head, f"  (mode: {r['mode']})")
    if r.get("graph_summary"):
        st.caption("Checked against the graph in the assignment text: " + r["graph_summary"])
    if r["first_error"]:
        fe = r["first_error"]
        where = fe["detail"] if fe["kind"] in ("dv_error", "aspath_error") else f"calculation {fe['detail'].split(':')[0]}" if fe["kind"] == "arithmetic_error" else f"forwarding table, destination {fe.get('node')}" if fe.get("row") is None and fe.get("node") else (f"row {fe['row']}, column {fe.get('node') or ''}" if fe.get("row") is not None else "")
        st.error(f"First wrong step: {where}. [verified by tool]")
        if r.get("echo"):
            e = r["echo"]
            st.warning(f"Before you rely on this: row {e['row']}, column {e['node']} was read as **{e['text']}**. Compare it with your page. "
                       "If your page says something different, fix the cell in the box above and check again.")
        basis = {"template": "rule-based hint", "model": "model's own knowledge", "both": "model, using your materials"}.get(r["hint"].get("basis"), "")
        st.info("Hint: " + r["hint"]["text"] + (f"  \n*({basis})*" if basis else ""))
        show_sources(r["sources"])
    for o, h in zip(r["omissions"], r["omission_hints"]):
        tag = {"verified": "verified by tool", "model_review": "model review, not verified"}.get(o.get("trust"), "")
        st.warning(f"Missing: {o['detail']} [{tag}]  \n{h['text']}")
        show_sources(r["omission_sources"][r["omissions"].index(o)])
    for n in r["label_notes"]:
        st.info(n["detail"] + " [checker note]")
    for v in r.get("verified_ok", []):
        st.success(f"Calculation check: {v['detail'].replace(': correct', '')} is arithmetically right. This checks only the calculation, not your reasoning or whether it answers the question.")
    if r.get("tf_summary"):
        st.caption(r["tf_summary"])
    if len([e for e in r["findings"] if e["severity"] == "error"]) > 1:
        st.caption(f"{len([e for e in r['findings'] if e['severity'] == 'error']) - 1} more verified problem(s) exist; fix the first one and check again.")
    for n in r.get("tool_notes", []):
        st.success(n + " [verified by simulation]")
    for u in r["unverified"]:
        st.write(f"Could not verify: {u['detail']} [cannot verify]")
    for n in r["notes"]:
        st.write(n)
    if r.get("review_summary"):
        st.caption(r["review_summary"] + " This is not a check that your answers are correct: a tool cannot verify them, and the model can be wrong.")
    if r.get("model_answer"):
        with st.expander("Show the model's own answer (it can be wrong)"):
            st.warning("This is the model's attempt, made without seeing your work. No tool checked it and it can be wrong, so do not treat it as the right answer. "
                       "If it differs from yours, that is a reason to re-check your working, not proof that you made a mistake.")
            st.write(r["model_answer"])
    if r.get("review_clear"):
        st.info("Every part of the question is answered. I could not check whether the answers are right: no tool covers this kind of question, "
                "and the model review would not reliably catch a wrong number, so a wrong answer would look the same here.")
    for f in r.get("review_notes", []):
        st.info(f"🤖 Model review (not verified): {f['detail']}  \nYou wrote: “{f['quote']}”")
        if f.get("source"):
            show_sources([f["source"]])
    if r.get("related"):
        st.write("Related in your materials (not tool-verified):")
        show_sources(r["related"])
    if r["deliverables"]:
        st.caption("Assignment asks for: " + "; ".join(r["deliverables"]))
    with st.expander("Trace file"):
        st.code(r["trace"])

with st.expander("Search my class materials"):
    q = st.text_input("Try a search (shows what the app can retrieve)", key="docq")
    if q:
        hits = docs.search(q, course, k=4)
        if not hits:
            st.write("Nothing in your materials matches. The app will not guess.")
        for h in hits:
            st.write(f"**{h['doc'].rsplit('.', 1)[0]}, {h['label']}**: {h['title']} (score {h['score']})")
            st.text(h["excerpt"])

"""
AI feedback on assignments.
Run locally:  streamlit run app.py
Secrets (passwords, API keys, models) live in .streamlit/secrets.toml or in Streamlit Cloud > Settings > Secrets.
Assignments and course settings live in course_config.json and are edited on the admin page (add ?admin to the URL).
"""
import hmac
import os
from html import escape

import streamlit as st

import core

st.set_page_config(page_title="Assignment feedback", page_icon="🧭", layout="centered")

# ---------------------------------------------------------------- settings from secrets
S = st.secrets
MODELS = [dict(m) for m in S.get("models", [])]
API_KEYS = dict(S.get("api_keys", {}))
TEMPLATE = S.get("system_prompt", core.DEFAULT_SYSTEM_PROMPT)
MAX_PER_ASSIGNMENT = int(S.get("max_submissions_per_assignment", 3))  # 0 = no limit
LOG_URL, LOG_TOKEN = S.get("log_webhook_url", ""), S.get("log_token", "")
SIMULATE = bool(S.get("simulate_models", False))
GH_TOKEN, GH_REPO, GH_BRANCH = S.get("github_token", ""), S.get("github_repo", ""), S.get("github_branch", "main")

PROVIDER_COLORS = {"anthropic": "#B4553A", "openai": "#10A37F", "google": "#3B6FE0", "openrouter": "#6B5BD2"}

# ---------------------------------------------------------------- look and feel
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bitter:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap');

:root { --ink:#17233A; --muted:#5B6B82; --line:#D5DCE5; --paper:#F4F6F8; --green:#17233A; --amber:#E8A33D; }
html, body, .stApp, [class*="st-"] { font-family: 'Source Sans 3', system-ui, sans-serif; }
.stApp { background: var(--paper); color: var(--ink); }
h1, h2, h3, .hero h1 { font-family: 'Bitter', Georgia, serif !important; letter-spacing: -0.005em; color: var(--ink); }
.block-container { padding-top: 2.2rem; max-width: 820px; }
p, li { line-height: 1.55; }

/* hero */
.hero { display:flex; align-items:center; gap:1.5rem; margin: 0 0 1.6rem; }
.hero-text { flex: 1 1 auto; }
.hero h1 { font-size: 2.6rem; line-height: 1.05; margin: 0 0 .5rem; font-weight: 700; }
.hero p { color: var(--muted); font-size: 1.08rem; margin: 0; max-width: 34em; }
.hero .course { color: var(--green); font-weight: 600; font-size: .98rem; margin-bottom: .35rem; }
.hero svg { flex: 0 0 210px; }
@media (max-width: 640px) { .hero svg { display:none; } .hero h1 { font-size: 2rem; } }
@media (prefers-reduced-motion: no-preference) {
  .hero .path { stroke-dasharray: 220; stroke-dashoffset: 220; animation: draw 1.6s .3s ease-out forwards; }
  .hero .goal { opacity: 0; animation: pop .4s 1.8s ease-out forwards; }
}
@keyframes draw { to { stroke-dashoffset: 0; } }
@keyframes pop { to { opacity: 1; } }

/* assignment tiles */
[class*="st-key-tile_"] button { width:100%; min-height: 3.2rem; justify-content:flex-start; border-radius: 10px;
  border: 1.5px solid var(--line); background: #fff; font-weight: 600; }
[class*="st-key-tile_"] button:disabled { background: transparent; border-style: dashed; color: #9AA6B8; }
[class*="st-key-tile_"] button[kind="primary"],
[class*="st-key-tile_"] [data-testid="stBaseButton-primary"] { background: var(--ink); border-color: var(--ink); color:#fff; }
button:focus-visible { outline: 3px solid var(--amber) !important; outline-offset: 2px; }

/* uploader */
[data-testid="stFileUploaderDropzone"] { border: 2px dashed var(--green); background: #fff; border-radius: 12px; padding: 1.4rem; }

/* model badge + small text */
.badge { display:inline-flex; align-items:center; gap:.45rem; font-weight:600; font-size:.95rem; color: var(--ink); }
.badge i { width:.7rem; height:.7rem; border-radius:50%; display:inline-block; }
.muted { color: var(--muted); font-size: .95rem; }
[data-testid="stVerticalBlockBorderWrapper"] h3 { font-size: 1.15rem; margin-top: 1rem; }
</style>
""",
    unsafe_allow_html=True,
)

HERO_SVG = """
<svg viewBox="0 0 210 150" width="210" height="150" role="img" aria-label="A search tree reaching its goal">
  <g stroke="#C5CEDA" stroke-width="2" fill="none">
    <path d="M105 18 L50 62"/><path d="M105 18 L160 62"/><path d="M50 62 L25 106"/><path d="M50 62 L75 106"/>
    <path d="M160 62 L135 106"/><path d="M160 62 L185 106"/><path d="M135 106 L120 138"/>
  </g>
  <path class="path" d="M105 18 L160 62 L135 106 L120 138" stroke="#17233A" stroke-width="3.5" fill="none" stroke-linecap="round"/>
  <g fill="#fff" stroke="#17233A" stroke-width="2">
    <circle cx="105" cy="18" r="8"/><circle cx="50" cy="62" r="7"/><circle cx="160" cy="62" r="7"/>
    <circle cx="25" cy="106" r="6"/><circle cx="75" cy="106" r="6"/><circle cx="135" cy="106" r="7"/><circle cx="185" cy="106" r="6"/>
  </g>
  <circle class="goal" cx="120" cy="138" r="9" fill="#E8A33D" stroke="#17233A" stroke-width="2"/>
</svg>"""


def hero(course_name: str, title: str, subtitle: str):
    st.markdown(
        f"""<div class="hero"><div class="hero-text"><div class="course">{escape(course_name)}</div>
        <h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>{HERO_SVG}</div>""",
        unsafe_allow_html=True,
    )


def badge(m: dict) -> str:
    color = PROVIDER_COLORS.get(m["provider"], "#8A97AB")
    sim = ", simulated" if SIMULATE else ""
    return f'<span class="badge"><i style="background:{color}"></i>Reviewed by {core.model_label(m)}{sim}</span>'


def same(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())


@st.cache_resource
def get_counter():
    return core.Counter()


def load_course() -> dict:
    try:
        return core.load_config()
    except Exception as e:  # noqa: BLE001
        st.error(f"course_config.json could not be read: {e}")
        return core.default_config()


counter = get_counter()
COURSE = load_course()
CALL = core.simulated_call if SIMULATE else core.call_model


def model_names_sentence() -> str:
    names = []
    for m in MODELS:
        label = core.PROVIDERS.get(m["provider"], {"name": m["provider"]})["name"]
        if label not in names:
            names.append(label)
    if not names:
        return "an AI model"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " or " + names[-1]


def how_it_works():
    names = model_names_sentence()
    limit = (f"Up to **{MAX_PER_ASSIGNMENT} requests per assignment**. " if MAX_PER_ASSIGNMENT > 0 else "")
    st.markdown(
        f"""
- Upload one zip with your code and PDF report. One AI model, picked at random from {names}, reviews both.
- You get written comments: what works, what to fix, and questions to think about. **It's not a grade.**
- Your files and the feedback aren't stored, so download the feedback to keep it. Staff only see who asked and when.
- Don't put your name or ID in your files.
- {limit}Remember: AI models can make mistakes.
"""
    )


def requests_used(sid: str, num: int, refresh: bool = False) -> int:
    """Successful requests so far: the sheet's count (cached per visit) or this instance's count, whichever is higher."""
    cache = st.session_state.setdefault("sheet_counts", {})
    if refresh or num not in cache:
        cache[num] = core.sheet_count(LOG_URL, LOG_TOKEN, sid, num)
    from_sheet = cache[num] or 0
    return max(from_sheet, counter.get(sid, num))


# ================================================================ student page
def student_page():
    if SIMULATE:
        st.info("Test mode: feedback is simulated.")
    hero(COURSE["course_name"], "Feedback on your assignment",
         "Get AI feedback on your work before you submit it.")

    if "student_id" not in st.session_state:
        left, right = st.columns([1, 1.25], gap="large")
        with left:
            st.subheader("Sign in")
            with st.form("login", border=False):
                sid = st.text_input("Student ID")
                pw = st.text_input("Course password", type="password", help="Your course staff shared it with you.")
                if st.form_submit_button("Sign in", type="primary", use_container_width=True):
                    if not sid.strip().isdigit():
                        st.error("Enter your student ID using digits only.")
                    elif not same(pw.strip(), S.get("course_password", "")):
                        st.error("That password isn't right. Check the course announcement.")
                    else:
                        st.session_state.student_id = sid.strip()
                        st.session_state.history = []
                        st.rerun()
        with right:
            st.subheader("How it works")
            how_it_works()
        return

    sid = st.session_state.student_id
    top_l, top_r = st.columns([4, 1])
    top_l.markdown(f'<span class="muted">Signed in as {escape(sid)}</span>', unsafe_allow_html=True)
    if top_r.button("Sign out", use_container_width=True):
        st.session_state.clear()
        st.rerun()

    # --- choose an assignment
    st.subheader("Choose an assignment")
    assignments = COURSE["assignments"]
    open_nums = [a["number"] for a in assignments if a["open"]]
    if not open_nums:
        st.info("No assignment is open for feedback right now.")
    if st.session_state.get("chosen") not in open_nums:
        st.session_state.chosen = open_nums[0] if open_nums else None

    for row_start in range(0, len(assignments), 3):
        cols = st.columns(3)
        for col, a in zip(cols, assignments[row_start:row_start + 3]):
            with col:
                chosen = st.session_state.chosen == a["number"]
                if st.button(f"Assignment {a['number']}", key=f"tile_{a['number']}", disabled=not a["open"],
                             type="primary" if chosen else "secondary", use_container_width=True):
                    st.session_state.chosen = a["number"]
                    st.rerun()
                sub = a["title"] if a["title"] != f"Assignment {a['number']}" else ""
                if not a["open"]:
                    sub = "Not open yet"
                elif a.get("due"):
                    sub = (sub + " – " if sub else "") + f"due {a['due']}"
                st.caption(sub or " ")

    if st.session_state.chosen is None:
        with st.expander("How it works"):
            how_it_works()
        return
    a = next(x for x in assignments if x["number"] == st.session_state.chosen)

    # --- submit
    st.subheader(a["title"])
    if a["show_instructions"]:
        pdf = core.read_assignment_pdf(a)
        if a.get("instructions"):
            with st.expander("Assignment instructions"):
                st.markdown(a["instructions"])
        if pdf:
            st.download_button("Download the assignment (PDF)", pdf, f"assignment{a['number']}.pdf",
                               "application/pdf", key=f"apdf_{a['number']}")

    up = st.file_uploader(
        "Upload your code and PDF report as one .zip file",
        type=["zip"],
        help="Put your .py files and your PDF report in one zip. Leave out datasets, images and virtual environments.",
        key=f"up_{a['number']}",
    )
    left = None
    if MAX_PER_ASSIGNMENT > 0:
        left = max(0, MAX_PER_ASSIGNMENT - requests_used(sid, a["number"]))
        st.markdown(f'<span class="muted">Requests left: <b>{left}</b> of {MAX_PER_ASSIGNMENT}</span>', unsafe_allow_html=True)
        if left == 0:
            st.info("You've used all your requests for this assignment.")
    if st.button("Get feedback", type="primary", disabled=not up or left == 0, use_container_width=True):
        handle_submit(sid, a, up)

    # --- feedback from this visit
    history = [h for h in st.session_state.get("history", []) if h["number"] == a["number"]]
    for i, h in enumerate(reversed(history)):
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(badge(h["model"]), unsafe_allow_html=True)
            c2.markdown(f'<div class="muted" style="text-align:right">{h["time"]}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="muted">Files read: {escape(", ".join(h["files"]))}</div>', unsafe_allow_html=True)
            st.markdown(h["feedback"])
            text = f"# Feedback: {a['title']}\n\nReviewed by {core.model_label(h['model'])}, {h['time']}\n\n{h['feedback']}\n"
            st.download_button("Download feedback", text.encode("utf-8"),
                               f"feedback_assignment{a['number']}_{len(history) - i}.md", "text/markdown",
                               key=f"dl_{a['number']}_{i}")
    if history:
        st.caption("This feedback isn't saved, so download it to keep it. Remember: AI models can make mistakes.")

    with st.expander("How it works"):
        how_it_works()


def handle_submit(sid, a, up):
    num = a["number"]
    try:
        sub = core.read_submission([(up.name, up.getvalue())])
    except core.SubmissionError as e:
        st.error(str(e))
        return
    if MAX_PER_ASSIGNMENT > 0 and requests_used(sid, num, refresh=True) >= MAX_PER_ASSIGNMENT:
        st.error("You've used all your requests for this assignment.")
        return
    counter.add(sid, num, +1)  # reserve now, so two quick clicks can't both pass the check
    row = {"time": core.now_local(), "student_id": sid, "assignment_no": num, "assignment": a["title"],
           "file_name": up.name}
    with st.spinner("Writing feedback. This usually takes under a minute."):
        try:
            model, feedback = core.generate_feedback(COURSE, a, sub, MODELS, API_KEYS, core.read_assignment_pdf(a),
                                                     TEMPLATE, caller=CALL)
        except Exception as e:  # noqa: BLE001
            counter.add(sid, num, -1)
            core.log_submission(LOG_URL, LOG_TOKEN, {**row, "model": "", "status": f"error: {e}"[:300]})
            st.error("The AI service didn't respond. This attempt wasn't counted. Try again in a few minutes.")
            return
    core.log_submission(LOG_URL, LOG_TOKEN, {**row, "model": core.model_label(model),
                                             "status": "ok (simulated)" if SIMULATE else "ok"})
    st.session_state.setdefault("history", []).append(
        {"number": num, "time": row["time"], "model": model, "files": sub.files, "feedback": feedback}
    )
    st.rerun()


# ================================================================ admin page
def save_course(cfg: dict, what: str, pdf_change: tuple[str, bytes | None] | None = None):
    """
    Saves the course settings here and, if connected, in GitHub. pdf_change = (path, bytes) to add or
    replace an assignment PDF, or (path, None) to delete it.
    """
    global COURSE
    cfg = core.normalize_config(cfg)
    if pdf_change:
        path, data = pdf_change
        if data is None:
            if os.path.exists(path):
                os.remove(path)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
    core.save_config_local(cfg)
    COURSE = cfg
    if GH_TOKEN and GH_REPO:
        try:
            if pdf_change:
                path, data = pdf_change
                if data is None:
                    core.github_delete_file(path, GH_TOKEN, GH_REPO, GH_BRANCH, f"Remove PDF for {what}")
                else:
                    core.github_put_file(path, data, GH_TOKEN, GH_REPO, GH_BRANCH, f"Update PDF for {what}")
            core.save_config_github(cfg, GH_TOKEN, GH_REPO, GH_BRANCH, message=f"Update {what}")
            st.success(f"Saved {what}. Students see the change now, and it's stored in GitHub.")
        except Exception as e:  # noqa: BLE001
            st.warning(f"Saved {what} for now, but GitHub didn't accept it ({e}). The change will be lost when the "
                       "app restarts. Check github_token and github_repo in Secrets.")
    else:
        st.warning(f"Saved {what} for now. GitHub isn't connected, so the change will be lost when the app restarts. "
                   "Connect GitHub (README, step 5) to keep your changes.")


def admin_page():
    hero(COURSE["course_name"], "Course admin", "Edit assignments, test feedback, check the setup.")
    if not st.session_state.get("is_admin"):
        with st.form("admin_login", border=False):
            pw = st.text_input("Admin password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                if same(pw, S.get("admin_password", "")):
                    st.session_state.is_admin = True
                    st.rerun()
                else:
                    st.error("That password isn't right.")
        return

    t1, t2, t3, t4 = st.tabs(["Assignments", "Course settings", "Test feedback", "Setup check"])

    # --- assignments
    with t1:
        num = st.radio("Assignment", [a["number"] for a in COURSE["assignments"]], horizontal=True,
                       format_func=lambda n: f"{n} {'●' if COURSE['assignments'][n - 1]['open'] else '○'}")
        a = COURSE["assignments"][num - 1]
        st.caption("● open for feedback   ○ closed")
        with st.form(f"edit_{num}"):
            title = st.text_input("Title", a["title"], help="Shown to students, e.g. 'Search algorithms'.")
            c1, c2 = st.columns(2)
            is_open = c1.toggle("Open for feedback", a["open"])
            show = c1.toggle("Show instructions to students", a["show_instructions"],
                             help="Off: the instructions and the PDF go only to the model.")
            due = c2.text_input("Due date (optional)", a.get("due", ""), placeholder="e.g. Dec 14")

            st.markdown("**The assignment**")
            current = core.read_assignment_pdf(a)
            if current:
                pages = core.pdf_page_count("assignment.pdf", current)
                st.caption(f"Current PDF: {a['pdf_file'].split('/')[-1]}, {pages} pages. "
                           "The model sees it as it is, including charts, tables and images.")
            new_pdf = st.file_uploader("Assignment PDF (optional)", type=["pdf"], key=f"apdf_up_{num}",
                                       help=f"Sent to the model with every request, including charts and tables. "
                                            f"Up to {core.MAX_ASSIGNMENT_PDF_PAGES} pages.")
            remove_pdf = st.checkbox("Remove the current PDF", key=f"rm_{num}") if current else False
            instructions = st.text_area(
                "Assignment instructions (text)", a["instructions"], height=200,
                help="Sent to the model. Students see it if 'Show instructions' is on. Markdown works. "
                     "If you upload a PDF, you can leave this short or empty.")
            focus = st.text_area(
                "What to check", a["focus_points"], height=260,
                help="Hidden from students. Sent only to the model. Write it per section, for both code and report: "
                     "what a correct answer must include, expected results, common mistakes, what doesn't matter.",
                placeholder="Section 1 (BFS):\n- Keeps a closed set so nodes aren't expanded twice\n- Common mistake: "
                            "goal test when a node is added to the queue\n\nSection 2 (A*):\n- Heuristic is "
                            "admissible, and the report explains why\n\nReport:\n- The chart of expanded nodes "
                            "matches what the code returns")
            if st.form_submit_button("Save assignment", type="primary"):
                cfg = core.normalize_config(COURSE)
                pdf_change = None
                path = core.assignment_pdf_path(num)
                if new_pdf is not None:
                    data = new_pdf.getvalue()
                    try:
                        core.check_assignment_pdf(data)
                    except core.SubmissionError as e:
                        st.error(str(e))
                        data = None
                    if data:
                        pdf_change = (path, data)
                        cfg["assignments"][num - 1]["pdf_file"] = path
                elif remove_pdf:
                    pdf_change = (path, None)
                    cfg["assignments"][num - 1]["pdf_file"] = ""
                cfg["assignments"][num - 1].update(
                    {"title": title.strip() or f"Assignment {num}", "open": is_open, "show_instructions": show,
                     "due": due.strip(), "instructions": instructions.strip(), "focus_points": focus.strip()})
                save_course(cfg, f"assignment {num}", pdf_change)

    # --- course settings
    with t2:
        with st.form("course"):
            name = st.text_input("Course name", COURSE["course_name"])
            context = st.text_area(
                "Course context", COURSE["course_context"], height=180,
                help="Sent to the model with every submission. Who the students are, course conventions and "
                     "definitions, and what the model shouldn't suggest.")
            max_words = st.slider("Maximum feedback length (words)", 150, 1000, int(COURSE["max_words"]), 50)
            if st.form_submit_button("Save course settings", type="primary"):
                cfg = core.normalize_config(COURSE)
                cfg.update({"course_name": name.strip(), "course_context": context.strip(), "max_words": max_words})
                save_course(cfg, "course settings")

    # --- test feedback
    with t3:
        st.write("Try a sample submission on each model. Nothing is logged or counted.")
        if not MODELS:
            st.info("Add at least one model in Secrets first.")
        else:
            num_t = st.selectbox("Assignment", [x["number"] for x in COURSE["assignments"]],
                                 format_func=lambda n: f"{n}. {COURSE['assignments'][n - 1]['title']}")
            labels = {f"{m['provider']}/{m['model']}": m for m in MODELS}
            chosen = st.multiselect("Models", list(labels), default=list(labels))
            up = st.file_uploader("Sample submission (.zip, .py or .pdf)", type=["zip", "py", "pdf", "ipynb"],
                                  accept_multiple_files=True, key="test_up")
            if st.button("Run test", type="primary", disabled=not up or not chosen):
                a = COURSE["assignments"][num_t - 1]
                try:
                    sub = core.read_submission([(u.name, u.getvalue()) for u in up])
                except core.SubmissionError as e:
                    st.error(str(e))
                else:
                    apdf = core.read_assignment_pdf(a)
                    apages = core.pdf_page_count("assignment.pdf", apdf) if apdf else 0
                    tokens = sub.approx_tokens() + apages * core.TOKENS_PER_PDF_PAGE
                    pl = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"  # noqa: E731
                    st.caption(f"Read {pl(len(sub.files), 'file')} ({pl(sub.pdf_pages, 'PDF page')}) and "
                               f"{pl(apages, 'page')} of assignment PDF: about {tokens:,} tokens.")
                    system, blocks = core.build_request(COURSE, a, sub, apdf, TEMPLATE)
                    with st.expander("What the model receives"):
                        st.code(system, language=None, wrap_lines=True)
                        attached = [b["name"] for b in blocks if b["type"] == "pdf"]
                        st.markdown("Then the code files as text" +
                                    (", and these PDFs as documents: " + ", ".join(attached) if attached else "."))
                    tabs = st.tabs([core.model_label(labels[c]) + f" · {labels[c]['model']}" for c in chosen])
                    for tab, c in zip(tabs, chosen):
                        m = labels[c]
                        with tab, st.spinner("Waiting for the model"):
                            try:
                                st.markdown(CALL(m["provider"], m["model"], system, blocks, API_KEYS))
                            except Exception as e:  # noqa: BLE001
                                st.error(f"{type(e).__name__}: {e}")

    # --- setup check
    with t4:
        st.markdown("**Models**")
        if not MODELS:
            st.error("No models in Secrets.")
        for m in MODELS:
            ok = SIMULATE or bool(API_KEYS.get(m["provider"]))
            st.markdown(f"{'✅' if ok else '❌'} {core.model_label(m)}: `{m['model']}`"
                        + ("" if ok else " (no API key)"))
        st.markdown("**Settings**")
        st.markdown("- Model calls: " + ("🧪 simulated (no API calls, no cost). Set `simulate_models = false` "
                                         "in Secrets when your API keys are ready." if SIMULATE else "✅ real API calls"))
        if MAX_PER_ASSIGNMENT > 0:
            kept = ("kept in the Google Sheet" if LOG_URL else
                    "⚠️ kept in memory only, so it resets when the app restarts. Connect the Google Sheet to keep it")
            st.markdown(f"- Feedback requests per student, per assignment: {MAX_PER_ASSIGNMENT} ({kept})")
        else:
            st.markdown("- Feedback requests per student, per assignment: no limit")
        st.markdown(f"- Saving to GitHub: {'✅ connected to ' + GH_REPO if GH_TOKEN and GH_REPO else '❌ not connected (edits are lost on restart)'}")
        st.markdown(f"- Submission log (Google Sheet): {'✅ connected' if LOG_URL else '❌ not connected'}")
        if LOG_URL and st.button("Send a test row to the sheet"):
            core.log_submission(LOG_URL, LOG_TOKEN, {"time": core.now_local(), "student_id": "TEST", "assignment_no": 0,
                                                     "assignment": "test", "file_name": "", "model": "",
                                                     "status": "test"}, background=False)
            n = core.sheet_count(LOG_URL, LOG_TOKEN, "TEST", 0)
            if n is None:
                st.error("The row was sent, but reading the count back failed. Check the Apps Script deployment "
                         "(README, step 2) and that log_token matches TOKEN in the script.")
            else:
                st.success("Connected. A test row was added to the sheet, and the request count can be read back.")
        st.markdown("**Student link**")
        st.write("Share the app's address without `?admin`.")


if "admin" in st.query_params:
    admin_page()
else:
    student_page()

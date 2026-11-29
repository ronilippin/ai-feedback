"""
אפליקציית משוב על מטלות. הרצה מקומית:  streamlit run app.py
ההגדרות (סיסמאות, מפתחות API, מודלים) נמצאות ב-.streamlit/secrets.toml
המטלות נמצאות ב-assignments.toml
"""
import hmac

import streamlit as st

import core

st.set_page_config(page_title="משוב על מטלות", page_icon="📝", layout="centered")

# יישור לימין לכל הממשק, חוץ מקוד
st.markdown(
    """<style>
    .stApp, .stMarkdown, .stTextInput, .stTextArea, .stSelectbox, .stRadio, .stCheckbox, .stAlert,
    [data-testid="stSidebar"], [data-testid="stFileUploader"] { direction: rtl; text-align: right; }
    code, pre, textarea { direction: ltr; text-align: left; }
    </style>""",
    unsafe_allow_html=True,
)

cfg = st.secrets
MODELS = [dict(m) for m in cfg.get("models", [])]
API_KEYS = dict(cfg.get("api_keys", {}))
SYSTEM_PROMPT = cfg.get("system_prompt", core.DEFAULT_SYSTEM_PROMPT)
SHOW_MODEL = bool(cfg.get("show_model_to_students", False))
MAX_PER_DAY = int(cfg.get("max_submissions_per_day", 5))
LOG_URL = cfg.get("log_webhook_url", "")
LOG_TOKEN = cfg.get("log_token", "")
UPLOAD_TYPES = sorted(e.lstrip(".") for e in core.ALLOWED_EXTENSIONS) + ["zip"]


def same(a: str, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())


@st.cache_resource
def get_limiter():
    return core.RateLimiter(MAX_PER_DAY)


limiter = get_limiter()

try:
    ASSIGNMENTS = core.load_assignments("assignments.toml")
except Exception as e:  # noqa: BLE001
    ASSIGNMENTS = []
    st.error(f"שגיאה בקובץ המטלות: {e}")


# ================================================================ סטודנטים
def student_page():
    st.title("📝 משוב על מטלה")

    if "student_id" not in st.session_state:
        st.write("הזינו מספר זהות ואת סיסמת הקורס.")
        with st.form("login"):
            sid = st.text_input("מספר זהות")
            pw = st.text_input("סיסמת הקורס", type="password")
            if st.form_submit_button("כניסה"):
                if not sid.strip().isdigit():
                    st.error("מספר זהות צריך להכיל ספרות בלבד.")
                elif same(pw.strip(), cfg.get("course_password", "")):
                    st.session_state.student_id = sid.strip()
                    st.session_state.history = []
                    st.rerun()
                else:
                    st.error("סיסמה שגויה.")
        return

    sid = st.session_state.student_id
    c1, c2 = st.columns([3, 1])
    c1.caption(f"מחובר/ת כ־{sid}")
    if c2.button("יציאה"):
        st.session_state.clear()
        st.rerun()

    open_assignments = [a for a in ASSIGNMENTS if a["is_open"]]
    if not open_assignments:
        st.info("אין כרגע מטלות פתוחות.")
        return

    titles = [a["title"] for a in open_assignments]
    a = open_assignments[titles.index(st.selectbox("בחרו מטלה", titles))]

    with st.expander("הנחיות המטלה"):
        st.markdown(a["instructions"])

    left = limiter.remaining(sid, a["title"])
    if MAX_PER_DAY > 0:
        st.caption(f"נשארו לך {left} הגשות למטלה הזו ב-24 השעות הקרובות.")

    st.write("העלו את כל קבצי העבודה ביחד (קבצי ‎.py‎ ו-PDF), או קובץ zip אחד שמכיל אותם.")
    ups = st.file_uploader("קבצי העבודה", type=UPLOAD_TYPES, accept_multiple_files=True)
    if st.button("שליחה לקבלת משוב", type="primary", disabled=not ups or left == 0):
        handle_submit(sid, a, ups)

    # משובים מהביקור הנוכחי (לא נשמרים אחרי יציאה)
    for i, h in enumerate(reversed(st.session_state.get("history", []))):
        if h["assignment"] != a["title"]:
            continue
        st.divider()
        st.markdown(f"**משוב על:** {h['file_name']} · {h['time']}")
        with st.container(border=True):
            st.markdown(h["feedback"])
        note = "המשוב נכתב על ידי מודל בינה מלאכותית ועלול לכלול טעויות. אם משהו לא נראה נכון, פנו למתרגלת."
        if SHOW_MODEL:
            note += f" (מודל: {h['model']})"
        st.caption(note)
        st.download_button("הורדת המשוב", h["feedback"].encode("utf-8"), f"feedback_{i}.md",
                           "text/markdown", key=f"dl_{h['time']}_{i}")
    if st.session_state.get("history"):
        st.info("המשוב לא נשמר במערכת. כדי לשמור אותו, הורידו אותו או העתיקו אותו לפני היציאה.")


def handle_submit(sid, a, ups):
    file_names = ", ".join(u.name for u in ups)
    try:
        content = core.extract_files([(u.name, u.getvalue()) for u in ups])
    except core.SubmissionError as e:
        st.error(str(e))
        return
    if not limiter.try_acquire(sid, a["title"]):
        st.error("הגעת למספר ההגשות המקסימלי למטלה הזו היום. נסו שוב מחר.")
        return
    row = {"time": core.now_local(), "student_id": sid, "assignment": a["title"], "file_name": file_names}
    with st.spinner("המודל קורא את העבודה, זה לוקח בדרך כלל עד דקה..."):
        try:
            model, feedback = core.generate_feedback(a, content, MODELS, API_KEYS, SYSTEM_PROMPT)
        except Exception as e:  # noqa: BLE001
            limiter.release(sid, a["title"])
            core.log_submission(LOG_URL, LOG_TOKEN, {**row, "model": "", "status": f"error: {e}"[:300]})
            st.error("הייתה תקלה בקבלת המשוב. ההגשה לא נספרה, אפשר לנסות שוב בעוד כמה דקות.")
            return
    core.log_submission(LOG_URL, LOG_TOKEN, {**row, "model": model, "status": "ok"})
    st.session_state.setdefault("history", []).append(
        {"assignment": a["title"], "file_name": file_names, "time": row["time"], "model": model, "feedback": feedback}
    )
    st.rerun()


# ================================================================ ניהול
def admin_page():
    st.title("⚙️ ניהול")
    if not st.session_state.get("is_admin"):
        pw = st.text_input("סיסמת ניהול", type="password")
        if st.button("כניסה"):
            if same(pw, cfg.get("admin_password", "")):
                st.session_state.is_admin = True
                st.rerun()
            else:
                st.error("סיסמה שגויה.")
        return

    st.subheader("מצב ההגדרות")
    for m in MODELS:
        has_key = "🧪 מצב הדגמה" if m["provider"] == "demo" else ("✅" if API_KEYS.get(m["provider"]) else "❌ חסר מפתח")
        st.write(f"- `{m['provider']}/{m['model']}` {has_key}")
    if not MODELS:
        st.error("לא הוגדרו מודלים ב-secrets.")
    st.write(f"- מטלות: {len(ASSIGNMENTS)} ({sum(a['is_open'] for a in ASSIGNMENTS)} פתוחות)")
    st.write(f"- מקסימום הגשות לסטודנט למטלה ביום: {MAX_PER_DAY if MAX_PER_DAY > 0 else 'ללא הגבלה'}")
    st.write(f"- רישום לגיליון Google: {'✅ מוגדר' if LOG_URL else '❌ לא מוגדר (לא נרשם מי הגיש)'}")
    if LOG_URL and st.button("שליחת שורת בדיקה לגיליון"):
        core.log_submission(LOG_URL, LOG_TOKEN, {"time": core.now_local(), "student_id": "TEST",
                                                 "assignment": "בדיקה", "file_name": "", "model": "",
                                                 "status": "test"}, background=False)
        st.success("נשלח. בדקי שהשורה הופיעה בגיליון.")

    st.subheader("בדיקת פרומפט")
    st.write("הריצי עבודה לדוגמה על כל המודלים, כדי לכוונן את ההנחיות. כלום לא נשמר ולא נספר.")
    if not ASSIGNMENTS or not MODELS:
        st.info("צריך לפחות מטלה אחת ומודל אחד.")
        return
    titles = [a["title"] for a in ASSIGNMENTS]
    a = ASSIGNMENTS[titles.index(st.selectbox("מטלה", titles, key="test_a"))]
    names = [f"{m['provider']}/{m['model']}" for m in MODELS]
    chosen = st.multiselect("מודלים להשוואה", names, default=names)
    ups = st.file_uploader("עבודה לדוגמה (אפשר כמה קבצים או zip)", type=UPLOAD_TYPES,
                           accept_multiple_files=True, key="test_up")
    if st.button("הרצה") and ups:
        try:
            content = core.extract_files([(u.name, u.getvalue()) for u in ups])
        except core.SubmissionError as e:
            st.error(str(e))
            return
        system, user = core.build_messages(a, content, SYSTEM_PROMPT)
        for m in MODELS:
            name = f"{m['provider']}/{m['model']}"
            if name not in chosen:
                continue
            st.markdown(f"#### {name}")
            with st.spinner(name):
                try:
                    st.markdown(core.call_model(m["provider"], m["model"], system, user, API_KEYS))
                except Exception as e:  # noqa: BLE001
                    st.error(f"{type(e).__name__}: {e}")


page = st.sidebar.radio("עמוד", ["הגשת מטלה", "ניהול"])
student_page() if page == "הגשת מטלה" else admin_page()

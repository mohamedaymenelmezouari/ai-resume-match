import streamlit as st
import json
import re
import io
import time
import requests
import pdfplumber
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ResumeAI – Match & Improve",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Background & fonts */
[data-testid="stAppViewContainer"] {
    background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
    color: #e0e0e0;
}
[data-testid="stSidebar"] {
    background: rgba(255,255,255,0.05);
    backdrop-filter: blur(10px);
    border-right: 1px solid rgba(255,255,255,0.1);
}
h1, h2, h3, h4 { color: #ffffff; }

/* Cards */
.card {
    background: rgba(255,255,255,0.07);
    border-radius: 16px;
    padding: 1.5rem 2rem;
    margin-bottom: 1.2rem;
    border: 1px solid rgba(255,255,255,0.12);
    backdrop-filter: blur(6px);
}

/* Score ring label */
.score-label {
    font-size: 2.8rem;
    font-weight: 800;
    text-align: center;
    background: linear-gradient(90deg, #a78bfa, #60a5fa);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.score-sub {
    text-align: center;
    color: #94a3b8;
    font-size: 0.9rem;
    margin-top: -0.5rem;
}

/* Skill pill */
.pill-missing {
    display: inline-block;
    background: rgba(239,68,68,0.2);
    border: 1px solid #ef4444;
    color: #fca5a5;
    border-radius: 999px;
    padding: 0.25rem 0.75rem;
    margin: 0.2rem;
    font-size: 0.82rem;
}
.pill-present {
    display: inline-block;
    background: rgba(34,197,94,0.2);
    border: 1px solid #22c55e;
    color: #86efac;
    border-radius: 999px;
    padding: 0.25rem 0.75rem;
    margin: 0.2rem;
    font-size: 0.82rem;
}

/* Improvement box */
.improve-box {
    background: rgba(99,102,241,0.15);
    border-left: 3px solid #818cf8;
    border-radius: 8px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0;
    font-size: 0.9rem;
    color: #e0e0e0;
}

/* Step indicator */
.step-badge {
    background: linear-gradient(90deg, #a78bfa, #60a5fa);
    color: white;
    border-radius: 50%;
    width: 28px; height: 28px;
    display: inline-flex;
    align-items: center; justify-content: center;
    font-weight: 700;
    margin-right: 0.5rem;
    font-size: 0.85rem;
}

/* Hide Streamlit branding */
#MainMenu, footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# ── Perplexity API helper ─────────────────────────────────────────────────────
PPLX_API_KEY = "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"
PPLX_MODEL   = "sonar"

def call_perplexity(system_prompt: str, user_prompt: str) -> str:
    """Send a chat-completion request to Perplexity and return the text."""
    headers = {
        "Authorization": f"Bearer {PPLX_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": PPLX_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 2000,
    }
    resp = requests.post(
        "https://api.perplexity.ai/chat/completions",
        headers=headers, json=payload, timeout=60
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


# ── PDF text extraction ───────────────────────────────────────────────────────
def extract_pdf_text(uploaded_file) -> str:
    with pdfplumber.open(io.BytesIO(uploaded_file.read())) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


# ── AI analysis ───────────────────────────────────────────────────────────────
def analyze_resume(cv_text: str, jd_text: str) -> dict:
    """Call Perplexity and parse the structured JSON result."""
    system = (
        "You are an expert HR analyst and career coach. "
        "Always respond ONLY with valid JSON — no markdown, no prose outside JSON."
    )
    user = f"""
Analyze how well this CV matches the job description. Return ONLY this JSON structure (no markdown):

{{
  "overall_score": <integer 0-100>,
  "skills_score": <integer 0-100>,
  "experience_score": <integer 0-100>,
  "education_score": <integer 0-100>,
  "culture_fit_score": <integer 0-100>,
  "missing_skills": ["skill1", "skill2", ...],
  "present_skills": ["skill1", "skill2", ...],
  "improvements": [
    {{"section": "Summary", "original": "...", "improved": "...", "reason": "..."}},
    ...
  ],
  "priority_actions": ["action1", "action2", "action3"],
  "strengths": ["str1", "str2", "str3"],
  "weaknesses": ["weak1", "weak2", "weak3"],
  "ats_keywords": ["kw1", "kw2", ...]
}}

CV:
{cv_text[:3000]}

Job Description:
{jd_text[:2000]}
"""
    raw = call_perplexity(system, user)
    # strip possible markdown fences
    clean = re.sub(r"```(?:json)?|```", "", raw).strip()
    return json.loads(clean)


# ── Gauge chart ───────────────────────────────────────────────────────────────
def gauge(value: int, label: str, color: str = "#818cf8") -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={"text": label, "font": {"color": "white", "size": 13}},
        number={"suffix": "%", "font": {"color": "white", "size": 22}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": "#94a3b8"},
            "bar": {"color": color},
            "bgcolor": "rgba(255,255,255,0.05)",
            "bordercolor": "rgba(255,255,255,0.1)",
            "steps": [
                {"range": [0,  50], "color": "rgba(239,68,68,0.15)"},
                {"range": [50, 75], "color": "rgba(234,179,8,0.15)"},
                {"range": [75,100], "color": "rgba(34,197,94,0.15)"},
            ],
        },
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=40, b=10, l=10, r=10),
        height=180,
        font_color="white",
    )
    return fig


def radar_chart(data: dict) -> go.Figure:
    categories = ["Skills", "Experience", "Education", "Culture Fit"]
    scores = [
        data.get("skills_score", 0),
        data.get("experience_score", 0),
        data.get("education_score", 0),
        data.get("culture_fit_score", 0),
    ]
    fig = go.Figure(go.Scatterpolar(
        r=scores + [scores[0]],
        theta=categories + [categories[0]],
        fill="toself",
        fillcolor="rgba(129,140,248,0.3)",
        line=dict(color="#818cf8", width=2),
        name="Your CV",
    ))
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(255,255,255,0.04)",
            radialaxis=dict(visible=True, range=[0, 100], tickfont=dict(color="#94a3b8")),
            angularaxis=dict(tickfont=dict(color="white")),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        margin=dict(t=20, b=20),
        height=300,
        font_color="white",
    )
    return fig


def bar_chart_gaps(missing: list, present: list) -> go.Figure:
    labels = (["✓ " + s for s in present[:8]] +
              ["✗ " + s for s in missing[:8]])
    values = [1] * len(present[:8]) + [1] * len(missing[:8])
    colors = (["rgba(34,197,94,0.7)"] * len(present[:8]) +
              ["rgba(239,68,68,0.7)"]  * len(missing[:8]))
    fig = go.Figure(go.Bar(
        x=labels, y=values,
        marker_color=colors,
        text=["Present"] * len(present[:8]) + ["Missing"] * len(missing[:8]),
        textposition="inside",
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(visible=False),
        xaxis=dict(tickfont=dict(color="white"), tickangle=-30),
        margin=dict(t=10, b=80, l=10, r=10),
        height=260,
        font_color="white",
        showlegend=False,
    )
    return fig


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎯 ResumeAI")
    st.markdown("*AI-powered CV analysis & coaching*")
    st.divider()

    st.markdown('<span class="step-badge">1</span> **Upload your CV**', unsafe_allow_html=True)
    cv_file = st.file_uploader("PDF or TXT", type=["pdf", "txt"], label_visibility="collapsed")

    st.markdown('<span class="step-badge">2</span> **Paste the Job Description**', unsafe_allow_html=True)
    jd_text = st.text_area("Job description", height=220, placeholder="Paste the full job posting here…", label_visibility="collapsed")

    st.markdown('<span class="step-badge">3</span> **Analyse**', unsafe_allow_html=True)
    analyse_btn = st.button("🚀 Analyse my CV", use_container_width=True, type="primary")

    st.divider()
    st.caption("Built by : Mohamed Aymen Elmezouari· AI Assistance · Streamlit")
    st.caption("Your data is never stored.")


# ── Main area ─────────────────────────────────────────────────────────────────
st.markdown("# 🎯 AI Resume Match & Improvement Assistant")
st.markdown("Upload your CV and a job description to get an instant AI-powered match score, skill gap analysis, and actionable improvements.")

if not cv_file and not jd_text:
    # Landing illustration
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('<div class="card"><h3>📊 Match Score</h3><p>Instant percentage match across skills, experience, education and culture fit.</p></div>', unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="card"><h3>🔍 Skill Gap Analysis</h3><p>Pinpoints missing keywords and skills the recruiter is looking for.</p></div>', unsafe_allow_html=True)
    with c3:
        st.markdown('<div class="card"><h3>✍️ AI Rewrite Suggestions</h3><p>Concrete bullet-point rewrites to make your CV stand out.</p></div>', unsafe_allow_html=True)
    st.info("👈  Fill in the sidebar to get started.")
    st.stop()


# ── Validate inputs ───────────────────────────────────────────────────────────
if analyse_btn:
    if not cv_file:
        st.error("Please upload your CV (PDF or TXT).")
        st.stop()
    if not jd_text.strip():
        st.error("Please paste a job description.")
        st.stop()

    # Extract CV text
    if cv_file.type == "application/pdf":
        cv_text = extract_pdf_text(cv_file)
    else:
        cv_text = cv_file.read().decode("utf-8", errors="ignore")

    if len(cv_text.strip()) < 50:
        st.error("Could not extract text from the CV. Try a text-based PDF.")
        st.stop()

    # Analyse
    with st.spinner("🤖 Analysing with Perplexity AI… this may take ~15 seconds"):
        try:
            result = analyze_resume(cv_text, jd_text)
            st.session_state["result"] = result
            st.session_state["cv_text"] = cv_text
        except json.JSONDecodeError:
            st.error("AI returned an unexpected format. Please try again.")
            st.stop()
        except Exception as e:
            st.error(f"API error: {e}")
            st.stop()


# ── Display results ───────────────────────────────────────────────────────────
if "result" in st.session_state:
    d = st.session_state["result"]

    # ── Tab layout ──
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Score Dashboard", "🔍 Skill Gap", "✍️ Improvements", "💡 Action Plan"])

    # ── Tab 1: Scores ──
    with tab1:
        overall = d.get("overall_score", 0)

        # Overall score hero
        col_score, col_radar = st.columns([1, 1.4])
        with col_score:
            st.markdown('<div class="card">', unsafe_allow_html=True)
            st.markdown(f'<div class="score-label">{overall}%</div>', unsafe_allow_html=True)
            st.markdown('<div class="score-sub">Overall Match Score</div>', unsafe_allow_html=True)
            st.markdown("<br>", unsafe_allow_html=True)

            # colour-coded verdict
            if overall >= 75:
                st.success("🟢 Strong Match — You're a great fit!")
            elif overall >= 50:
                st.warning("🟡 Moderate Match — Some gaps to address.")
            else:
                st.error("🔴 Weak Match — Significant improvements needed.")

            st.markdown("<br>", unsafe_allow_html=True)
            # Progress bar
            st.progress(overall / 100, text=f"Match: {overall}%")
            st.markdown("</div>", unsafe_allow_html=True)

        with col_radar:
            st.markdown('<div class="card">', unsafe_allow_html=True)
            st.markdown("**Score Breakdown (Radar)**")
            st.plotly_chart(radar_chart(d), use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        # Sub-gauges
        st.markdown("### Detailed Scores")
        gc1, gc2, gc3, gc4 = st.columns(4)
        gauge_data = [
            (gc1, d.get("skills_score",      0), "Skills Match",    "#818cf8"),
            (gc2, d.get("experience_score",  0), "Experience",      "#60a5fa"),
            (gc3, d.get("education_score",   0), "Education",       "#34d399"),
            (gc4, d.get("culture_fit_score", 0), "Culture Fit",     "#f472b6"),
        ]
        for col, val, label, color in gauge_data:
            with col:
                st.plotly_chart(gauge(val, label, color), use_container_width=True)

        # Strengths & weaknesses
        sw1, sw2 = st.columns(2)
        with sw1:
            st.markdown('<div class="card"><h4>💪 Strengths</h4>', unsafe_allow_html=True)
            for s in d.get("strengths", []):
                st.markdown(f"✅ {s}")
            st.markdown("</div>", unsafe_allow_html=True)
        with sw2:
            st.markdown('<div class="card"><h4>⚠️ Weaknesses</h4>', unsafe_allow_html=True)
            for w in d.get("weaknesses", []):
                st.markdown(f"❌ {w}")
            st.markdown("</div>", unsafe_allow_html=True)

    # ── Tab 2: Skill Gap ──
    with tab2:
        missing = d.get("missing_skills", [])
        present = d.get("present_skills", [])
        ats     = d.get("ats_keywords", [])

        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("### Skill Coverage Chart")
        if missing or present:
            st.plotly_chart(bar_chart_gaps(missing, present), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

        pg1, pg2 = st.columns(2)
        with pg1:
            st.markdown('<div class="card"><h4>✅ Skills You Have</h4>', unsafe_allow_html=True)
            if present:
                pills = " ".join(f'<span class="pill-present">{s}</span>' for s in present)
                st.markdown(pills, unsafe_allow_html=True)
            else:
                st.write("None detected.")
            st.markdown("</div>", unsafe_allow_html=True)

        with pg2:
            st.markdown('<div class="card"><h4>❌ Missing Skills</h4>', unsafe_allow_html=True)
            if missing:
                pills = " ".join(f'<span class="pill-missing">{s}</span>' for s in missing)
                st.markdown(pills, unsafe_allow_html=True)
            else:
                st.success("No critical skills missing!")
            st.markdown("</div>", unsafe_allow_html=True)

        # ATS keywords
        if ats:
            st.markdown('<div class="card"><h4>🔑 ATS Keywords to Add</h4><p>Include these exact terms in your CV to pass Applicant Tracking Systems.</p>', unsafe_allow_html=True)
            kw_pills = " ".join(f'<span class="pill-missing">{k}</span>' for k in ats)
            st.markdown(kw_pills, unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

    # ── Tab 3: Improvements ──
    with tab3:
        improvements = d.get("improvements", [])
        if not improvements:
            st.info("No specific rewrites generated — your CV looks good!")
        else:
            for i, imp in enumerate(improvements, 1):
                with st.expander(f"✏️ Suggestion {i}: {imp.get('section', 'Section')}", expanded=(i == 1)):
                    c_orig, c_new = st.columns(2)
                    with c_orig:
                        st.markdown("**Original**")
                        st.markdown(f'<div class="improve-box" style="border-left-color:#ef4444">{imp.get("original","—")}</div>', unsafe_allow_html=True)
                    with c_new:
                        st.markdown("**AI-Improved**")
                        st.markdown(f'<div class="improve-box">{imp.get("improved","—")}</div>', unsafe_allow_html=True)
                    st.caption(f"💡 Why: {imp.get('reason','')}")

    # ── Tab 4: Action Plan ──
    with tab4:
        actions = d.get("priority_actions", [])
        st.markdown("### 🏆 Your Priority Action Plan")
        st.markdown("Focus on these steps to maximise your chances:")
        st.markdown("<br>", unsafe_allow_html=True)

        for idx, action in enumerate(actions, 1):
            urgency = "🔴 High" if idx == 1 else ("🟡 Medium" if idx == 2 else "🟢 Lower")
            st.markdown(f'<div class="card"><strong>{idx}. {action}</strong><br><small>Priority: {urgency}</small></div>', unsafe_allow_html=True)

        st.divider()
        # Download action plan as text
        plan_txt = "AI Resume Match – Action Plan\n" + "="*40 + "\n\n"
        plan_txt += f"Overall Match Score: {d.get('overall_score',0)}%\n\n"
        plan_txt += "Priority Actions:\n"
        for i, a in enumerate(actions, 1):
            plan_txt += f"  {i}. {a}\n"
        plan_txt += "\nMissing Skills:\n"
        for s in missing:
            plan_txt += f"  • {s}\n"

        st.download_button(
            "⬇️ Download Action Plan (TXT)",
            data=plan_txt,
            file_name="resume_action_plan.txt",
            mime="text/plain",
            use_container_width=True,
        )

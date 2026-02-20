# 🎯 ResumeAI – Match & Improvement Assistant

An AI-powered Streamlit prototype that analyses how well a CV matches a job description and provides actionable improvement suggestions.

## Features

- **Match Score Dashboard** – Overall + breakdown scores (Skills, Experience, Education, Culture Fit) with gauge charts and a radar chart
- **Skill Gap Analysis** – Visual comparison of present vs. missing skills; ATS keyword suggestions
- **AI Rewrite Suggestions** – Side-by-side original vs. improved bullet points with reasoning
- **Priority Action Plan** – Ranked list of actions + downloadable TXT report

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Streamlit (tabs, file_uploader, download_button, progress) |
| AI / NLP | Perplexity AI (`sonar` model) |
| Charts | Plotly (gauge, radar, bar) |
| PDF parsing | pdfplumber |

## Setup & Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Architecture

```
User Input (CV + JD)
      │
      ▼
Text Extraction (pdfplumber)
      │
      ▼
Perplexity AI API  ←──  Structured prompt → JSON response
      │
      ▼
Streamlit UI (scores / gaps / rewrites / action plan)
```

## Notes

- CV text is sent only to the Perplexity API for analysis; nothing is stored.
- Only the first 3 000 characters of the CV and 2 000 of the JD are sent (cost/latency optimisation).

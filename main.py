import os
import re
import json
import base64
from dotenv import load_dotenv
from email.message import EmailMessage
from datetime import datetime
from tavily import TavilyClient
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

load_dotenv()

# ================= CONFIGURATION =================
LOCATIONS = ["Jaipur", "Gurugram", "Noida", "Bengaluru"]
TARGET_ROLES = [
    "Data Analyst fresher full time",
    "Junior Data Scientist full time",
    "Python SQL Power BI Developer full time",
    "Junior Machine Learning Engineer full time",
    "GenAI Associate full time",
    "Data Analyst internship",
    "Junior Data Scientist internship",
    "Python SQL Power BI Developer internship",
    "Junior Machine Learning Engineer internship",
    "GenAI Associate internship",
]
MIN_MATCH_SCORE = 65  # Only draft emails for roles scoring >= 65/100
MAX_RESULTS_PER_QUERY = 5
RESUME_PATH = "resume.txt"
GITHUB_URL = "https://github.com/harsh5145sharma-ux"
STATE_FILE = "seen_jobs.json"
SCOPES = ["https://www.googleapis.com/auth/gmail.compose"]
# =================================================


def load_seen_jobs():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_seen_jobs(seen):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(seen))[-500:], f, indent=2)


def get_gmail_service():
    """Authenticate Gmail API using environment variables (for GitHub Actions) or token.json (local)."""
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    elif os.getenv("GMAIL_REFRESH_TOKEN"):
        creds = Credentials(
            token=None,
            refresh_token=os.getenv("GMAIL_REFRESH_TOKEN"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=os.getenv("GMAIL_CLIENT_ID"),
            client_secret=os.getenv("GMAIL_CLIENT_SECRET"),
            scopes=SCOPES,
        )

    if not creds:
        raise RuntimeError(
            "Gmail credentials not found. Run setup_gmail_auth.py locally first "
            "or set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, and GMAIL_REFRESH_TOKEN."
        )

    if not creds.valid and creds.refresh_token:
        creds.refresh(Request())

    return build("gmail", "v1", credentials=creds)


def search_recent_jobs(tavily_client, seen_urls):
    jobs = []
    for loc in LOCATIONS:
        for role in TARGET_ROLES:
            query = f"{role} jobs in {loc} apply email"
            try:
                res = tavily_client.search(
                    query=query,
                    max_results=MAX_RESULTS_PER_QUERY,
                    days=1,
                    include_answer=False,
                )
            except Exception as e:
                print(f"[WARN] Search failed for '{query}': {e}")
                continue

            for item in res.get("results", []):
                url = item.get("url", "").strip()
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                jobs.append({
                    "location": loc,
                    "role_query": role,
                    "title": item.get("title", "Untitled Role"),
                    "url": url,
                    "snippet": item.get("content", ""),
                })
    return jobs


def analyze_and_draft(gemini_client, job, resume_text):
    prompt = f"""
You are an expert technical recruiter and career assistant.
Compare the job opening below against the candidate's resume.

JOB OPENING:
- Title: {job['title']}
- Target Location: {job['location']}
- URL: {job['url']}
- Content Snippet: {job['snippet']}

CANDIDATE RESUME:
{resume_text}

CANDIDATE GITHUB: {GITHUB_URL}

Return ONLY a valid JSON object with these exact keys:
{{
  "match_score": integer between 0 and 100,
  "is_full_time": boolean,
  "company_name": "string (best guess or 'Hiring Team')",
  "hr_email": "string (exact email extracted from snippet, or empty string '')",
  "subject": "string (crisp email subject line)",
  "body": "string (concise 110-140 word cold application email referencing relevant resume skills, projects, and the GitHub URL)"
}}
"""
    try:
        response = gemini_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"[WARN] Gemini analysis failed for {job['url']}: {e}")
        return None


def create_gmail_draft(service, to_email, subject, body_text, job_url):
    msg = EmailMessage()
    recipient = to_email.strip() if to_email and "@" in to_email else "REPLACE_WITH_HR_EMAIL@company.com"
    footer = f"\n\n---\nJob Link: {job_url}\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    msg.set_content(body_text + footer)
    msg["To"] = recipient
    msg["Subject"] = subject

    encoded_msg = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    draft = service.users().drafts().create(
        userId="me",
        body={"message": {"raw": encoded_msg}}
    ).execute()
    return draft.get("id")


def main():
    tavily_key = os.getenv("TAVILY_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not tavily_key or not gemini_key:
        raise RuntimeError("Missing TAVILY_API_KEY or GEMINI_API_KEY environment variable.")

    with open(RESUME_PATH, "r", encoding="utf-8") as f:
        resume_text = f.read()

    tavily_client = TavilyClient(api_key=tavily_key)
    gemini_client = genai.Client(api_key=gemini_key)
    gmail_service = get_gmail_service()

    seen_urls = load_seen_jobs()
    jobs = search_recent_jobs(tavily_client, seen_urls)
    print(f"[INFO] Found {len(jobs)} new job listings.")

    drafts_created = 0
    for job in jobs:
        analysis = analyze_and_draft(gemini_client, job, resume_text)
        if not analysis:
            continue

        score = int(analysis.get("match_score", 0))
        is_ft = analysis.get("is_full_time", True)
        if score >= MIN_MATCH_SCORE and is_ft:
            draft_id = create_gmail_draft(
                gmail_service,
                analysis.get("hr_email", ""),
                analysis.get("subject", f"Application: {job['title']}"),
                analysis.get("body", ""),
                job["url"],
            )
            drafts_created += 1
            print(f"[DRAFT CREATED] Score {score} | {job['title']} ({job['location']}) | Draft ID: {draft_id}")
        else:
            print(f"[SKIP] Score {score} | Full-time={is_ft} | {job['title']}")

    save_seen_jobs(seen_urls)
    print(f"[DONE] Total Gmail drafts created today: {drafts_created}")


if __name__ == "__main__":
    main()

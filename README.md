# Daily Job Hunter & Gmail Draft Agent

Automatically searches for full-time openings across multiple locations every morning at **8:00 AM IST**, scores them against your resume with Gemini, and creates tailored draft emails directly in your **Gmail Drafts** folder.

## Files Included
- `main.py` – Searches Tavily for recent jobs, scores them with Gemini, creates Gmail drafts
- `setup_gmail_auth.py` – One-time script to generate Gmail OAuth tokens
- `resume.txt` – Paste your full latest resume here
- `requirements.txt` – Python dependencies
- `.github/workflows/daily_job_agent.yml` – Free daily scheduler via GitHub Actions
- `.env.example` – Template for local testing

## Quick Setup
1. **Install dependencies:** `pip install -r requirements.txt`
2. **Get API keys:** Gemini API key (Google AI Studio) & Tavily API key (tavily.com)
3. **Enable Gmail API** in Google Cloud Console, download `credentials.json` into this folder
4. **Run** `python setup_gmail_auth.py` once to create `token.json` and print your GitHub Secrets
5. **Test locally:** Set `GEMINI_API_KEY` and `TAVILY_API_KEY`, then run `python main.py`
6. **Automate daily:** Push this repo (private!) to GitHub and add the 5 secrets in **Settings -> Secrets and variables -> Actions**.

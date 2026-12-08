# Placement AI – Autonomous Multi-Agent Job Recommendation System

Placement AI is an autonomous 10-agent Python system that discovers, verifies, ranks, and delivers top off-campus fresher & 0–2 year tech job opportunities directly to Telegram (`@OffCampusxBot`).

## Architecture (10 Agents)
1. **Job Platform Discovery Agent**: Concurrently queries Greenhouse, Lever, Ashby, SmartRecruiters, Remotive, Arbeitnow, and LinkedIn public feeds.
2. **MNC Career Discovery Agent**: Monitors official MNC career APIs (e.g., Amazon Jobs, NVIDIA Workday, and configured ATS boards).
3. **Job Validity Verification Agent**: Verifies active status, official apply URLs, deadlines, and rejects closed/fraudulent listings.
4. **Independent Cross-Verification Agent**: Follows redirects and cross-checks employer identity and role presence.
5. **Freshness Verification Agent**: Enforces strict 72-hour max age (prioritizing <=24h) and rejects unknown posting dates.
6. **Eligibility Verification Agent**: Filters for MCA/BCA, 0–2 years experience, and extracts matched/missing skills.
7. **Salary & Company Research Agent**: Extracts official CTC/stipend in LPA or uses verified cache; displays `Not Disclosed` when unsupported.
8. **Duplicate Detection Agent**: Prevents duplicates via SHA-256 content hash, canonical URL, company+job ID, and MongoDB Atlas history.
9. **Intelligent Recommendation Agent**: Scores 0–100 (Skills 30, Education 25, Experience 20, Freshness 15, Reputation 10) and selects top 3–4 jobs.
10. **Telegram Notification Agent**: Sends formatted cards with inline `Apply Now` buttons and atomic daily cap enforcement (max 12/day).

## Local Usage
```powershell
.\.venv\Scripts\python.exe main.py --test-telegram
.\.venv\Scripts\python.exe main.py --test-database
.\.venv\Scripts\python.exe main.py --test-sources
.\.venv\Scripts\python.exe main.py --dry-run
.\.venv\Scripts\python.exe main.py --discover
.\.venv\Scripts\python.exe main.py --send
.\.venv\Scripts\python.exe main.py --schedule
```

## Cloud Deployment Notes (GitHub Actions)
- Configured in `.github/workflows/daily_jobs.yml` for `02:30 UTC` (08:00 IST), `08:30 UTC` (14:00 IST), and `13:30 UTC` (19:00 IST).
- GitHub Actions cron schedules may experience 5–20 minute queue delays on free-tier runners.
- Scheduling is disabled until a manual `workflow_dispatch` test succeeds.

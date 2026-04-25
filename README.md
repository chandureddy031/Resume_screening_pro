# TalentAI - AI-Powered Recruitment System

An intelligent, end-to-end recruitment automation platform that screens candidates, scores resumes, detects bias, makes hiring decisions, and sends notification emails — all through a multi-agent AI pipeline.

---

## Overview

TalentAI replaces manual resume screening with a seven-stage agentic workflow. An HR team member uploads a resume through the dashboard, and the system autonomously parses the document, matches it against a job description, scores the candidate, checks for bias indicators, makes a preliminary hiring decision, and dispatches a notification email to the candidate — without any manual steps in between.

Candidates flagged as borderline are held in a Human-in-the-Loop (HITL) queue where an HR reviewer can approve or reject them with a single click, triggering the appropriate email automatically.

---

## Key Features

- Resume parsing from PDF and TXT files using AI extraction
- Job description matching across ten predefined engineering and product roles
- Skill gap analysis with matched and missing skill breakdown
- AI-generated candidate scoring on a 0 to 100 scale with reasoning
- Bias detection covering age, gender, educational prestige, and name indicators
- Automated hiring decision logic with three outcomes: shortlist, reject, or pending review
- Automated email dispatch to candidates on final decision
- Human-in-the-Loop review queue for borderline candidates
- Real-time dashboard with stats, candidate cards, score rings, and match bars
- Persistent in-memory candidate state across all pipeline stages

---

## Agent Pipeline

The system processes each candidate through seven sequential agents managed by the RecruitmentGraph orchestrator.

| Stage | Agent | Responsibility |
|-------|-------|----------------|
| 1 | Resume Parser | Extracts skills, experience, and education from raw resume text |
| 2 | JD Generator | Loads or generates a job description for the target role |
| 3 | Skill Matcher | Compares candidate skills against JD requirements |
| 4 | Scoring Agent | Assigns a score from 0 to 100 with AI-generated reasoning |
| 5 | Bias Checker | Flags potential bias indicators in the resume |
| 6 | Decision Agent | Determines shortlist, reject, or pending review outcome |
| 7 | Email Agent | Sends shortlist or rejection email via Gmail SMTP |

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python, Flask, Flask-CORS |
| AI Model | OpenRouter API (nvidia/nemotron-3-super-120b) |
| Email | Gmail SMTP with App Password |
| PDF Parsing | PyPDF2 |
| Frontend | Vanilla HTML, CSS, JavaScript |
| State Management | Python dataclasses with in-memory storage |

---

## Project Structure

```
talentai/
├── main.py              # Flask API server, all route definitions
├── graph.py             # RecruitmentGraph orchestrator
├── agents.py            # All seven agent functions
├── state.py             # CandidateState dataclass and enums
├── prompts.py           # Role database and AI prompt templates
├── requirements.txt     # Python dependencies
└── templates/
    └── index.html       # Full dashboard UI
└── static/
    └── style.css        # Dark theme stylesheet
```

---

## Installation

### Prerequisites

- Python 3.9 or higher
- A Gmail account with an App Password configured
- An OpenRouter API key

### Steps

```bash
# Clone the repository
git clone https://github.com/yourusername/talentai.git
cd talentai

# Install dependencies
pip install -r requirements.txt

# Run the server
python main.py
```

The application will be available at http://127.0.0.1:5000

---

## Configuration

Open `agents.py` and update the following constants at the top of the file:

```python
OPENROUTER_API_KEY = "your_openrouter_api_key_here"
GMAIL_EMAIL        = "your_gmail_address@gmail.com"
GMAIL_PASSWORD     = "your_gmail_app_password_here"
```

To generate a Gmail App Password: Google Account Settings, then Security, then 2-Step Verification, then App Passwords.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/submit | Submit candidate with file upload (multipart/form-data) |
| GET | /api/roles | List all available roles |
| GET | /api/candidates | Fetch all candidates |
| GET | /api/candidates/filter?status= | Filter by status |
| GET | /api/candidate/:id/details | Full candidate details |
| POST | /api/candidate/:id/hitl | Submit HR approve or reject decision |

### Submit Candidate Request

```
POST /api/submit
Content-Type: multipart/form-data

Fields:
  name    - Candidate full name
  email   - Candidate email address
  role    - Role key (e.g. software_engineer, data_scientist)
  resume  - PDF or TXT file
```

### HITL Decision Request

```
POST /api/candidate/:id/hitl
Content-Type: application/json

{
  "decision": "approve" or "reject",
  "notes": "Optional HR notes"
}
```

---

## Decision Logic

| Score | Bias Present | Outcome |
|-------|-------------|---------|
| Above 80 | Any | Shortlist |
| 60 to 80 | No | Shortlist |
| 60 to 80 | Yes | Pending HITL Review |
| Below 60 | Any | Reject |

---

## Available Roles

- Software Engineer
- Data Scientist
- DevOps Engineer
- Frontend Developer
- Backend Developer
- Product Manager
- UX Designer
- QA Engineer
- ML Engineer
- Solutions Architect

---

## Email Behavior

Shortlisted candidates receive a congratulations email with their matched skills and next steps. Rejected candidates receive a professional feedback email listing areas for improvement. Emails are dispatched automatically after the decision agent runs, or immediately after an HR reviewer submits a HITL decision.

---

## Candidate Status Flow

```
PROCESSING  ->  SHORTLIST        ->  email sent automatically
            ->  PENDING_REVIEW   ->  HR approves  ->  APPROVED + email sent
                                 ->  HR rejects   ->  REJECTED_BY_HR + email sent
            ->  REJECTED         ->  email sent automatically
```

---

## License

This project is licensed under the MIT License.

---

## Author

Built as a demonstration of multi-agent AI workflows applied to real-world HR automation. The system is designed to be extended with additional agents, role databases, ATS integrations, and calendar scheduling.


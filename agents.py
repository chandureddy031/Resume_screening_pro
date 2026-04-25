import json
import re
import requests
from io import BytesIO
from state import CandidateState, Skill, Experience, Education, CandidateStatus
from prompts import (
    ROLES_DATABASE, RESUME_PARSER_PROMPT, MATCHING_PROMPT, 
    SCORING_PROMPT, BIAS_CHECK_PROMPT, DECISION_PROMPT,
    IMPROVEMENT_EMAIL_PROMPT, ACCEPTANCE_EMAIL_PROMPT
)
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from datetime import datetime

OPENROUTER_API_KEY = ""
GMAIL_EMAIL = ""
GMAIL_PASSWORD = ""

def call_openrouter(prompt: str, model: str = "nvidia/nemotron-3-super-120b-a12b:free") -> str:
    """Call OpenRouter API"""
    try:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 2048
        }
        response = requests.post(url, headers=headers, json=data, timeout=30)
        if response.status_code == 200:
            result = response.json()
            return result["choices"][0]["message"]["content"]
        else:
            return f"Error: {response.status_code}"
    except Exception as e:
        return f"Error: {str(e)}"

# ============ AGENT 1: PARSE RESUME TEXT ============
def parse_resume_text(state: CandidateState, resume_text: str) -> CandidateState:
    """Parse resume text and extract information"""
    try:
        state.resume_text = resume_text
        
        # Parse with AI
        prompt = f"""Extract from this resume text:
1. Skills (technical and soft)
2. Work experience (titles, companies, duration)
3. Education (degrees, fields, institutions)

Resume: {resume_text[:2000]}

Return JSON with keys: skills, experience, education
Each skill: {{"name": "skill", "proficiency": "intermediate"}}
Each exp: {{"title": "", "company": "", "duration": "", "description": ""}}
Each edu: {{"degree": "", "field": "", "institution": "", "year": ""}}
"""
        response = call_openrouter(prompt)
        
        # Extract JSON
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            
            # Skills
            for skill in parsed.get("skills", []):
                if isinstance(skill, dict):
                    state.skills.append(Skill(
                        name=skill.get("name", ""),
                        proficiency=skill.get("proficiency", "intermediate")
                    ))
            
            # Experience
            for exp in parsed.get("experience", []):
                if isinstance(exp, dict):
                    state.experience.append(Experience(
                        title=exp.get("title", ""),
                        company=exp.get("company", ""),
                        duration=exp.get("duration", ""),
                        description=exp.get("description", "")
                    ))
            
            # Education
            for edu in parsed.get("education", []):
                if isinstance(edu, dict):
                    state.education.append(Education(
                        degree=edu.get("degree", ""),
                        field=edu.get("field", ""),
                        institution=edu.get("institution", ""),
                        year=edu.get("year", "")
                    ))
    except Exception as e:
        print(f"Resume parsing error: {e}")
        state.skills = [Skill(name="Unable to parse", proficiency="unknown")]
    
    return state

# ============ AGENT 2: JD GENERATOR/FETCHER ============
def generate_or_fetch_jd(state: CandidateState, custom_jd: str = None) -> CandidateState:
    """Generate or fetch job description"""
    role_key = state.role.lower().replace(" ", "_")
    
    if custom_jd:
        state.job_description = custom_jd
    elif role_key in ROLES_DATABASE:
        state.job_description = ROLES_DATABASE[role_key]["jd"]
    else:
        # Generate with AI
        prompt = f"Generate a job description for a {state.role} position. Include responsibilities and required skills."
        state.job_description = call_openrouter(prompt)
    
    # Extract skills from JD
    state.required_skills = extract_skills_from_text(state.job_description)
    
    return state

def extract_skills_from_text(text: str) -> list:
    """Extract skills from text"""
    keywords = [
        "python", "java", "javascript", "typescript", "c++", "golang", "rust", "kotlin",
        "sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
        "aws", "gcp", "azure", "docker", "kubernetes", "jenkins", "github",
        "react", "vue", "angular", "node.js", "express", "django", "flask",
        "machine learning", "tensorflow", "pytorch", "scikit-learn", "nlp",
        "git", "linux", "unix", "agile", "scrum", "devops", "ci/cd",
        "api", "rest", "graphql", "microservices", "terraform",
        "communication", "leadership", "teamwork", "problem-solving", "analytics"
    ]
    
    text_lower = text.lower()
    found_skills = [skill for skill in keywords if skill in text_lower]
    return list(set(found_skills))

# ============ AGENT 3: MATCHING AGENT ============
def match_skills(state: CandidateState) -> CandidateState:
    """Match candidate skills with JD requirements"""
    candidate_skill_names = [s.name.lower() for s in state.skills]
    required_skills_lower = [s.lower() for s in state.required_skills]
    
    # Exact matching
    matched = []
    for req_skill in required_skills_lower:
        for cand_skill in candidate_skill_names:
            if req_skill in cand_skill or cand_skill in req_skill:
                matched.append(req_skill)
                break
    
    state.matched_skills = list(set(matched))
    state.missing_skills = [s for s in required_skills_lower if s not in matched]
    state.match_percentage = len(matched) / len(required_skills_lower) * 100 if required_skills_lower else 0
    
    return state

# ============ AGENT 4: SCORING AGENT ============
def score_candidate(state: CandidateState) -> CandidateState:
    """Score candidate based on resume and JD match"""
    experience_years = len(state.experience)
    
    prompt = f"""Score this candidate for {state.role} role on 0-100 scale.

Match %: {state.match_percentage}
Skills: {', '.join([s.name for s in state.skills][:10])}
Missing: {', '.join(state.missing_skills[:5])}
Experience: {experience_years} roles

Return JSON: {{"score": 0-100, "reasoning": "why this score"}}
"""
    
    response = call_openrouter(prompt)
    
    try:
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            state.score = int(parsed.get("score", 50))
            state.reasoning = parsed.get("reasoning", "")
    except:
        state.score = int(state.match_percentage)
        state.reasoning = f"Match percentage: {state.match_percentage}%"
    
    return state

# ============ AGENT 5: BIAS CHECK AGENT ============
def check_bias(state: CandidateState) -> CandidateState:
    """Check for bias indicators in resume"""
    prompt = f"""Check for bias indicators in this resume:

Name: {state.name}
Text: {state.resume_text[:1500]}

Look for: age hints, gender hints, college prestige, name/ethnicity indicators

Return JSON: {{"bias_indicators": ["list"], "has_bias": true/false}}
"""
    
    response = call_openrouter(prompt)
    
    try:
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            state.bias_indicators = parsed.get("bias_indicators", [])
            state.has_bias = parsed.get("has_bias", False)
    except:
        state.bias_indicators = []
        state.has_bias = False
    
    return state

# ============ AGENT 6: DECISION AGENT ============
def make_decision(state: CandidateState) -> CandidateState:
    """Make automatic hiring decision"""
    prompt = f"""Make hiring decision:

Score: {state.score}
Bias: {state.has_bias}
Bias List: {', '.join(state.bias_indicators)}

Logic:
- Score > 80 → shortlist
- Score 60-80 no bias → shortlist
- Score 60-80 with bias → maybe (needs review)
- Score < 60 → reject

Return JSON: {{"decision": "shortlist/maybe/reject", "explanation": ""}}
"""
    
    response = call_openrouter(prompt)
    
    try:
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            decision = parsed.get("decision", "reject").lower()
            state.decision = decision
    except:
        if state.score > 80:
            state.decision = "shortlist"
        elif state.score >= 60 and not state.has_bias:
            state.decision = "shortlist"
        elif state.score >= 60 and state.has_bias:
            state.decision = "maybe"
        else:
            state.decision = "reject"
    
    # Set status
    if state.decision == "shortlist":
        state.status = CandidateStatus.SHORTLIST
    elif state.decision == "maybe":
        state.status = CandidateStatus.PENDING_REVIEW
    else:
        state.status = CandidateStatus.REJECTED
    
    return state

# ============ AGENT 7: HITL AGENT ============
def hitl_review(state: CandidateState, hr_decision: str, hr_notes: str = "") -> CandidateState:
    """Human-in-the-loop review"""
    state.hr_decision = hr_decision
    state.hr_notes = hr_notes
    
    if hr_decision.lower() == "approve":
        state.status = CandidateStatus.APPROVED
    else:
        state.status = CandidateStatus.REJECTED_BY_HR
    
    state.updated_at = datetime.now().isoformat()
    return state

# ============ AGENT 8: EMAIL AGENT ============
def send_email(state: CandidateState, email_type: str) -> CandidateState:
    """Send email to candidate"""
    try:
        if email_type == "shortlist":
            subject = f"🎉 Congratulations! You're Shortlisted for {state.role}"
            body = f"""Hi {state.name},

Great news! We're impressed with your profile and skills. You've been shortlisted for the {state.role} position!

Score: {state.score}/100
Matched Skills: {', '.join(state.matched_skills[:5]) or 'See your profile for details'}

Next steps will be sent soon. Thank you for applying!

Best regards,
Recruitment Team"""
            
        else:  # rejection
            subject = f"Thank You for Applying for {state.role}"
            body = f"""Hi {state.name},

Thank you for your interest in the {state.role} position. We've reviewed your application carefully.

While your profile was impressive, we've decided to move forward with other candidates at this time.

Areas to develop: {', '.join(state.missing_skills[:5]) or 'Continue building skills'}

We'd love to see you apply for future opportunities!

Best regards,
Recruitment Team"""
        
        # Send via Gmail
        msg = MIMEMultipart()
        msg["From"] = GMAIL_EMAIL
        msg["To"] = state.email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_EMAIL, GMAIL_PASSWORD)
            server.send_message(msg)
        
        state.email_sent = True
        state.email_status = f"{email_type}_sent"
        
    except Exception as e:
        state.email_status = f"error: {str(e)}"
    
    return state

# ============ AGENT 9: INPUT AGENT ============
def create_candidate(name: str, email: str, role: str) -> CandidateState:
    """Create candidate state"""
    import uuid
    return CandidateState(
        candidate_id=str(uuid.uuid4())[:8],
        name=name,
        email=email,
        role=role
    )
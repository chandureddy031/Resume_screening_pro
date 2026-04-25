from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

class CandidateStatus(str, Enum):
    PROCESSING = "processing"
    SHORTLIST = "shortlist"
    REJECTED = "rejected"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED_BY_HR = "rejected_by_hr"

@dataclass
class Skill:
    name: str
    proficiency: str = "intermediate"
    matched: bool = False

@dataclass
class Experience:
    title: str
    company: str
    duration: str
    description: str = ""

@dataclass
class Education:
    degree: str
    field: str
    institution: str
    year: str = ""

@dataclass
class CandidateState:
    candidate_id: str
    name: str
    email: str
    role: str
    resume_text: str = ""
    
    # Extracted Resume Data
    skills: List[Skill] = field(default_factory=list)
    experience: List[Experience] = field(default_factory=list)
    education: List[Education] = field(default_factory=list)
    
    # JD Data
    job_description: str = ""
    required_skills: List[str] = field(default_factory=list)
    
    # Matching Results
    matched_skills: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)
    match_percentage: float = 0.0
    
    # Scoring
    score: int = 0
    reasoning: str = ""
    
    # Bias Check
    bias_indicators: List[str] = field(default_factory=list)
    has_bias: bool = False
    
    # Decision
    decision: str = "pending"  # shortlist, reject, maybe
    
    # HITL
    hr_decision: str = ""
    hr_notes: str = ""
    
    # Status
    status: CandidateStatus = field(default=CandidateStatus.PROCESSING)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Email
    email_sent: bool = False
    email_status: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "skills": [{"name": s.name, "proficiency": s.proficiency, "matched": s.matched} for s in self.skills],
            "experience": [{"title": e.title, "company": e.company, "duration": e.duration} for e in self.experience],
            "education": [{"degree": e.degree, "field": e.field, "institution": e.institution} for e in self.education],
            "matched_skills": self.matched_skills,
            "missing_skills": self.missing_skills,
            "match_percentage": self.match_percentage,
            "score": self.score,
            "reasoning": self.reasoning,
            "bias_indicators": self.bias_indicators,
            "has_bias": self.has_bias,
            "decision": self.decision,
            "status": self.status.value,
            "hr_decision": self.hr_decision,
            "hr_notes": self.hr_notes,
            "email_sent": self.email_sent,
            "email_status": self.email_status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
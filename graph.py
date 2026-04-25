from state import CandidateState
from agents import (
    parse_resume_text, generate_or_fetch_jd, match_skills, score_candidate,
    check_bias, make_decision, hitl_review, send_email, create_candidate
)

class RecruitmentGraph:
    def __init__(self):
        self.candidates = {}
    
    def process_candidate(self, candidate_id: str) -> CandidateState:
        """Get candidate state"""
        return self.candidates.get(candidate_id)
    
    def create_candidate(self, name: str, email: str, role: str) -> CandidateState:
        """Create new candidate"""
        state = create_candidate(name, email, role)
        self.candidates[state.candidate_id] = state
        return state
    
    def parse_resume(self, candidate_id: str, resume_text: str) -> CandidateState:
        """Step 1: Parse Resume"""
        state = self.candidates[candidate_id]
        state = parse_resume_text(state, resume_text)
        self.candidates[candidate_id] = state
        return state
    
    def generate_jd(self, candidate_id: str, custom_jd: str = None) -> CandidateState:
        """Step 2: Generate/Fetch JD"""
        state = self.candidates[candidate_id]
        state = generate_or_fetch_jd(state, custom_jd)
        self.candidates[candidate_id] = state
        return state
    
    def match_skills(self, candidate_id: str) -> CandidateState:
        """Step 3: Match Skills"""
        state = self.candidates[candidate_id]
        state = match_skills(state)
        self.candidates[candidate_id] = state
        return state
    
    def score_candidate(self, candidate_id: str) -> CandidateState:
        """Step 4: Score Candidate"""
        state = self.candidates[candidate_id]
        state = score_candidate(state)
        self.candidates[candidate_id] = state
        return state
    
    def check_bias(self, candidate_id: str) -> CandidateState:
        """Step 5: Check Bias"""
        state = self.candidates[candidate_id]
        state = check_bias(state)
        self.candidates[candidate_id] = state
        return state
    
    def make_decision(self, candidate_id: str) -> CandidateState:
        """Step 6: Make Decision"""
        state = self.candidates[candidate_id]
        state = make_decision(state)
        self.candidates[candidate_id] = state
        return state
    
    def run_full_pipeline(self, candidate_id: str, resume_text: str, custom_jd: str = None) -> CandidateState:
        """Run complete pipeline"""
        self.parse_resume(candidate_id, resume_text)
        self.generate_jd(candidate_id, custom_jd)
        self.match_skills(candidate_id)
        self.score_candidate(candidate_id)
        self.check_bias(candidate_id)
        self.make_decision(candidate_id)
        
        # Auto-send emails based on decision
        state = self.candidates[candidate_id]
        if state.decision == "shortlist":
            state = send_email(state, "shortlist")
        elif state.decision == "reject":
            state = send_email(state, "rejection")
        
        self.candidates[candidate_id] = state
        return state
    
    def hitl_decision(self, candidate_id: str, decision: str, notes: str = "") -> CandidateState:
        """Submit HITL decision"""
        state = self.candidates[candidate_id]
        state = hitl_review(state, decision, notes)
        
        # Send email based on HITL decision
        if decision.lower() == "approve":
            state = send_email(state, "shortlist")
        else:
            state = send_email(state, "rejection")
        
        self.candidates[candidate_id] = state
        return state
    
    def get_all_candidates(self) -> list:
        """Get all candidates"""
        return list(self.candidates.values())
    
    def get_candidates_by_status(self, status: str) -> list:
        """Filter candidates by status"""
        return [c for c in self.candidates.values() if c.status.value == status]
from pydantic import BaseModel, Field  # type: ignore


class ResumeAnalysisSchema(BaseModel):
    candidate_profile: list[str] = Field(default_factory=list)
    skill_evidence_map: list[str] = Field(default_factory=list)
    attack_vectors: list[str] = Field(default_factory=list)
    genuine_strengths: list[str] = Field(default_factory=list)
    company_fit: list[str] = Field(default_factory=list)
    interview_strategy: list[str] = Field(default_factory=list)


class QuestionPlanSchema(BaseModel):
    opening_question: str = ""
    question_sequences: list[str] = Field(default_factory=list)
    scenario_questions: list[str] = Field(default_factory=list)
    closing_question: str = ""
    time_distribution: list[str] = Field(default_factory=list)


class EvaluatorSchema(BaseModel):
    score: int = 5
    understanding_level: str = "surface"
    buzzword_heavy: bool = False
    feedback: str = ""
    next_action: str = "next_question"


class VoiceConfidenceSchema(BaseModel):
    confidence_score: float = 0.5
    hesitation: str = "medium"
    misalignment_detection: str = "low"


class DepthProberSchema(BaseModel):
    follow_up_question: str = ""


class OrchestratorSchema(BaseModel):
    next_move: str = "next_question"
    reason: str = ""


class SessionReportSchema(BaseModel):
    overall_score: float = 0.0
    hire_signal: str = "lean_no"
    credibility_score: int = 0
    resume_fit_score: int = 0
    resume_fit_interpretation: str = "Likely inflated resume"
    ai_reasoning_trace: list[str] = Field(default_factory=list)
    ai_reasoning_events: list[dict[str, str]] = Field(default_factory=list)
    pattern_observed: str = ""
    hiring_verdict_explanation: list[str] = Field(default_factory=list)
    reasoning: list[str] = Field(default_factory=list)
    skill_map: list[str] = Field(default_factory=list)
    voice_confidence_profile: list[str] = Field(default_factory=list)
    standout_moments: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    company_fit: list[str] = Field(default_factory=list)
    onboarding_focus: list[str] = Field(default_factory=list)

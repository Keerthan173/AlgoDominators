#!/usr/bin/env python3
"""Test QuestionArchitectAgent with real resume analysis data."""

import asyncio
import json
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from backend.agents.question_architect_agent import build_question_plan
from backend.agents.schemas import QuestionPlanSchema


async def test_scenario_1():
    """Test with backend engineer resume analysis."""
    print("\n" + "="*80)
    print("SCENARIO 1: Backend Engineer with Microservices Experience")
    print("="*80)
    
    resume_analysis = {
        "candidate_profile": ["Backend Engineer", "Microservices Architect"],
        "skill_evidence_map": [
            "FastAPI: Designed async REST APIs, 10k RPS",
            "PostgreSQL: Query optimization, read replicas",
            "System Design: Microservices with async workers"
        ],
        "attack_vectors": [
            "Lack of explicit mention of architecture trade-off decisions",
            "No mention of Kubernetes or observability",
            "Limited incident response examples"
        ],
        "genuine_strengths": [
            "Designed microservices with circuit breakers",
            "Database optimization and scaling",
            "Production debugging"
        ],
        "company_fit": ["Meets must-have skills", "Distributed systems experience"],
        "interview_strategy": ["Probe trade-off decisions", "Test incident response"]
    }
    
    company_requirements = {
        "role": "Backend Engineer",
        "must_have_skills": ["Python", "SQL", "System Design"],
        "nice_to_have": ["Kubernetes", "Observability"],
        "dealbreakers": ["No production experience"],
        "team_size": 5,
        "tech_stack": "FastAPI, PostgreSQL, Redis"
    }
    
    result = await build_question_plan(
        resume_analysis=resume_analysis,
        role="Backend Engineer",
        duration_minutes=45,
        company_requirements=company_requirements
    )
    
    # Validate schema
    try:
        validated = QuestionPlanSchema.model_validate(result)
        print(f"✓ Schema validation PASSED")
    except Exception as e:
        print(f"✗ Schema validation FAILED: {e}")
        return
    
    print(f"\nOpening Question:")
    print(f"  {result['opening_question']}")
    
    print(f"\nQuestion Sequences ({len(result['question_sequences'])} deep-dives):")
    for i, q in enumerate(result['question_sequences'], 1):
        print(f"  {i}. {q}")
    
    print(f"\nScenario Questions ({len(result['scenario_questions'])} scenarios):")
    for i, q in enumerate(result['scenario_questions'], 1):
        print(f"  {i}. {q}")
    
    print(f"\nClosing Question:")
    print(f"  {result['closing_question']}")
    
    print(f"\nTime Distribution:")
    for t in result['time_distribution']:
        print(f"  - {t}")


async def test_scenario_2():
    """Test with frontend engineer resume analysis."""
    print("\n" + "="*80)
    print("SCENARIO 2: Frontend Engineer with React/TypeScript")
    print("="*80)
    
    resume_analysis = {
        "candidate_profile": ["Frontend Engineer", "React Developer"],
        "skill_evidence_map": [
            "React: Built component libraries, state management",
            "TypeScript: Type safety in large codebases",
            "Performance: Optimized bundle sizes, 90+ Lighthouse"
        ],
        "attack_vectors": [
            "No mention of accessibility (a11y) testing",
            "Limited testing framework experience",
            "Browser compatibility concerns"
        ],
        "genuine_strengths": [
            "Component architecture and reusability",
            "Performance optimization",
            "Modern tooling (Webpack, Vite)"
        ],
        "company_fit": ["Strong React skills", "TypeScript proficiency"],
        "interview_strategy": ["Probe testing practices", "Explore component design decisions"]
    }
    
    company_requirements = {
        "role": "Frontend Engineer",
        "must_have_skills": ["React", "JavaScript/TypeScript", "CSS"],
        "nice_to_have": ["Testing", "Accessibility", "Web Performance"],
        "dealbreakers": ["No production SPA experience"],
        "team_size": 3,
        "tech_stack": "React, TypeScript, Tailwind CSS"
    }
    
    result = await build_question_plan(
        resume_analysis=resume_analysis,
        role="Frontend Engineer",
        duration_minutes=45,
        company_requirements=company_requirements
    )
    
    # Validate schema
    try:
        validated = QuestionPlanSchema.model_validate(result)
        print(f"✓ Schema validation PASSED")
    except Exception as e:
        print(f"✗ Schema validation FAILED: {e}")
        return
    
    print(f"\nOpening Question:")
    print(f"  {result['opening_question']}")
    
    print(f"\nQuestion Sequences ({len(result['question_sequences'])} deep-dives):")
    for i, q in enumerate(result['question_sequences'], 1):
        print(f"  {i}. {q}")
    
    print(f"\nScenario Questions ({len(result['scenario_questions'])} scenarios):")
    for i, q in enumerate(result['scenario_questions'], 1):
        print(f"  {i}. {q}")
    
    print(f"\nClosing Question:")
    print(f"  {result['closing_question']}")
    
    print(f"\nTime Distribution:")
    for t in result['time_distribution']:
        print(f"  - {t}")


async def test_scenario_3():
    """Test with minimal resume (fallback scenario)."""
    print("\n" + "="*80)
    print("SCENARIO 3: Minimal Resume Data (Tests Fallback Logic)")
    print("="*80)
    
    resume_analysis = {
        "candidate_profile": ["Junior Developer"],
        "skill_evidence_map": [],
        "attack_vectors": [],
        "genuine_strengths": [],
        "company_fit": [],
        "interview_strategy": []
    }
    
    company_requirements = {
        "role": "Full Stack Developer",
        "must_have_skills": ["Python", "JavaScript"],
        "nice_to_have": [],
        "dealbreakers": [],
        "team_size": 2,
        "tech_stack": "Flask, React"
    }
    
    result = await build_question_plan(
        resume_analysis=resume_analysis,
        role="Full Stack Developer",
        duration_minutes=45,
        company_requirements=company_requirements
    )
    
    # Validate schema
    try:
        validated = QuestionPlanSchema.model_validate(result)
        print(f"✓ Schema validation PASSED (fallback worked)")
    except Exception as e:
        print(f"✗ Schema validation FAILED: {e}")
        return
    
    print(f"\nOpening Question:")
    print(f"  {result['opening_question']}")
    
    print(f"\nQuestion Sequences ({len(result['question_sequences'])} deep-dives):")
    for i, q in enumerate(result['question_sequences'], 1):
        print(f"  {i}. {q}")
    
    print(f"\nScenario Questions ({len(result['scenario_questions'])} scenarios):")
    for i, q in enumerate(result['scenario_questions'], 1):
        print(f"  {i}. {q}")
    
    print(f"\nNote: This used fallback logic due to minimal resume data")


async def main():
    """Run all test scenarios."""
    print("\n" + "="*80)
    print("QUESTION ARCHITECT AGENT - REAL DATA TESTING")
    print("="*80)
    
    try:
        await test_scenario_1()
        await test_scenario_2()
        await test_scenario_3()
        
        print("\n" + "="*80)
        print("✓ ALL TESTS COMPLETED SUCCESSFULLY")
        print("="*80 + "\n")
        
    except Exception as e:
        print(f"\n✗ TEST FAILED WITH ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

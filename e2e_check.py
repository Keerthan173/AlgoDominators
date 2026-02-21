import asyncio
import json
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"


def post(path, payload, token=None):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get(path, token=None):
    req = urllib.request.Request(BASE + path, method="GET")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


async def run():
    email = "hackathon.hr@example.com"
    try:
        reg = post("/auth/register", {"name": "HR User", "email": email, "password": "pass1234"})
    except urllib.error.HTTPError:
        reg = post("/auth/login", {"email": email, "password": "pass1234"})
    token = reg["access_token"]

    me = get("/auth/me", token)

    cfg = post(
        "/api/company/config",
        {
            "role_requirements": ["Build scalable backend systems"],
            "must_have_skills": ["FastAPI", "SQL", "System Design"],
            "dealbreakers": ["No production debugging examples"],
            "nice_to_have": ["Kubernetes"],
            "evaluation_weights": {"resume_threshold": 0},
        },
    )

    upload = post(
        "/api/resume/upload",
        {
            "name": "Candidate One",
            "email": "candidate.one@example.com",
            "resume_text": "Built FastAPI APIs, optimized SQL queries, handled incidents and scaling bottlenecks.",
        },
    )
    candidate_id = upload["candidate_id"]

    analyzed = post(
        "/api/resume/analyze",
        {
            "candidate_id": candidate_id,
            "resume_text": "Built FastAPI APIs, optimized SQL queries, handled incidents and scaling bottlenecks.",
            "role": "Backend Engineer",
        },
    )

    qgen = post(
        "/api/questions/generate",
        {
            "candidate_id": candidate_id,
            "role": "Backend Engineer",
            "duration_minutes": 45,
        },
    )
    interview_id = qgen["interview_id"]
    questions = get(f"/api/interview/{interview_id}/questions")["questions"]

    started = post(
        "/api/interview/start",
        {
            "candidate_id": candidate_id,
            "role": "Backend Engineer",
            "duration_minutes": 45,
            "interview_id": interview_id,
        },
    )
    status = get(f"/api/interview/{interview_id}/status")

    import websockets

    ws_payload = {}
    async with websockets.connect(f"ws://127.0.0.1:8000/interviews/{interview_id}/live") as ws:
        await ws.send("ping")
        await ws.recv()

        qtext = questions[0]["text"] if questions else "How do you debug production latency spikes?"
        answer_resp = post(
            f"/api/interview/{interview_id}/answer",
            {
                "question": qtext,
                "candidate_answer": "I inspect p95 latency, error trends, trace spans, DB plans, and deployment diff before rollback with safeguards.",
            },
        )
        ws_payload = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))

    next_resp = post(f"/api/interview/{interview_id}/next", {"decision": "accept"})
    ended = post(f"/api/interview/{interview_id}/end", {"notes": "E2E test"})
    report = get(f"/api/interview/{interview_id}/report")

    voice = post("/api/voice/transcribe", {"text": "hello from microphone"})
    analytics = get("/api/analytics/dashboard")

    result = {
        "auth_ok": bool(me.get("email")),
        "company_config_ok": "company_requirements" in cfg,
        "resume_analysis_ok": "resume_analysis_json" in analyzed,
        "screening_decision": analyzed.get("screening_decision"),
        "question_plan_ok": "question_plan_json" in qgen,
        "start_status": started.get("status"),
        "status_state": status.get("status"),
        "answer_keys": sorted(list(answer_resp.keys())),
        "ws_type": ws_payload.get("type"),
        "ws_keys": sorted(list(ws_payload.keys())),
        "next_status": next_resp.get("status"),
        "end_status": ended.get("status"),
        "report_keys": sorted(list(report.keys())),
        "voice_ok": voice.get("provider") == "mock-whisper",
        "analytics_ok": all(
            k in analytics
            for k in [
                "total_interviews",
                "completed_interviews",
                "average_overall_score",
                "hire_signal_breakdown",
            ]
        ),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(run())

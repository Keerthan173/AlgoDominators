import json
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8000"


def post(path, payload):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode("utf-8"), method="POST")
    req.add_header("Content-Type", "application/json")
    return urllib.request.urlopen(req)


post(
    "/api/company/config",
    {
        "role_requirements": [],
        "must_have_skills": [],
        "dealbreakers": [],
        "nice_to_have": [],
        "evaluation_weights": {"resume_threshold": 99},
    },
).read()

candidate_id = json.loads(
    post(
        "/api/resume/upload",
        {"name": "Gate Test 2", "email": "gate2@test.com", "resume_text": "short"},
    ).read()
)["candidate_id"]

analysis = json.loads(
    post(
        "/api/resume/analyze",
        {"candidate_id": candidate_id, "resume_text": "short", "role": "Backend Engineer"},
    ).read()
)

print("screening_decision", analysis.get("screening_decision"))

try:
    post(
        "/api/questions/generate",
        {"candidate_id": candidate_id, "role": "Backend Engineer", "duration_minutes": 30},
    ).read()
    print("questions_gate", "FAILED")
except urllib.error.HTTPError as error:
    print("questions_gate_status", error.code)

# 🚀 Autonomous AI Hiring Agent  
### Credibility-Based Technical Interview Intelligence Platform

---

## 🧠 Overview

Autonomous AI Hiring Agent is a full-stack AI-powered technical interview platform that evaluates **credibility**, not just correctness.

Instead of asking generic questions, the system:

- Verifies resume claims  
- Cross-checks GitHub activity  
- Evaluates interview depth  
- Detects buzzword-heavy answers  
- Produces explainable hiring decisions  

This platform behaves like a senior technical interviewer — not a chatbot.

---

## 🎯 Problem We Solve

Traditional hiring tools:
- Trust resume blindly
- Ask static question banks
- Give black-box scoring

Our system:

> Compares resume claims, real coding evidence, and interview reasoning to measure trustworthiness.

We don’t score talent.  
We score **credibility of claims**.

---

## 🏗️ Architecture

### 🔹 Backend
- FastAPI (Python)
- Modular AI Agents
- SQLite Database
- WebSocket Real-Time Updates
- GitHub API Integration

### 🔹 Frontend
- React + Vite
- Zustand State Management
- Dynamic Interview Dashboard
- Real-Time AI Feedback Panel

### 🔹 AI Engine
- Groq LLM (Reasoning)
- Multi-Agent System:
  - ResumeAgent
  - QuestionArchitectAgent
  - EvaluatorAgent
  - DepthProberAgent
  - OrchestratorAgent
  - SessionAnalystAgent

---

## ⚙️ Core Intelligence Flow

1. Resume uploaded  
2. ResumeAgent extracts claims  
3. GitHub evidence analyzed  
4. Question plan generated dynamically  
5. Candidate answers evaluated live  
6. Follow-up questions auto-generated  
7. Credibility score calculated  
8. Final hiring signal explained  

---

## 📊 Resume Fit Score (Credibility Model)

The system calculates a deterministic credibility score based on:

| Signal | Weight |
|--------|--------|
| Interview Depth | 40% |
| Claim Consistency | 35% |
| External Evidence | 25% |

### Hiring Logic

- **< 50 → Lean No**  
- **50–65 → Hold**  
- **> 65 → Lean Yes**  
- **> 75 → Strong Yes**  

This makes hiring explainable and measurable.

---

## 🔎 GitHub Evidence Verification

The backend:

- Fetches public repositories  
- Detects backend-related technologies  
- Checks activity level  
- Matches resume claims against real work  

The AI reasons only on structured evidence — not webpage scraping.

---

## 🚀 Setup Instructions

---

### 1️⃣ Clone Repository

```bash
git clone https://github.com/<your-username>/<repo-name>.git
cd Autonomous-AI-Hiring-Agent
```

2️⃣ Backend Setup
cd backend
python -m venv venv
Activate Environment

Windows

venv\Scripts\activate

Mac/Linux

source venv/bin/activate
Install Dependencies
pip install -r requirements.txt
Create Environment File

Create:

backend/.env

Add:

GROQ_API_KEY=your_groq_api_key_here
Run Backend
uvicorn main:app --reload

Backend runs at:

http://localhost:8000
3️⃣ Frontend Setup

Open new terminal:

cd frontend
npm install
npm run dev

Frontend runs at:

http://localhost:5173
🗄️ Database

SQLite database auto-creates:

interviewai.db

No manual configuration required.

🔐 Security Notes

Do NOT commit:

.env

venv/

node_modules/

interviewai.db

Ensure they are included in .gitignore.

🧪 Example Use Case
Scenario 1

Candidate claims Kubernetes
GitHub shows no deployment configs
Interview explanation shallow
Credibility decreases
Final verdict: Lean No

Scenario 2

Understated resume
Strong GitHub backend projects
Deep tradeoff explanations
Credibility increases
Final verdict: Lean Yes

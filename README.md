# RecruitOps

Multi-tenant hiring platform: LangGraph screens a candidate, **code** scores them, and a human always decides. The LLM never writes `final_score` or a hire/reject number.

## What works today (Phases 0–7)

- Recruiter: register, jobs, rankings, compare, evaluate, screen decision, interview plan, interviewer review, final hire/reject
- Candidate: register with org slug, resume PDF, apply, answer interview questions
- LangGraph: evaluation subgraph (parallel agents) → recruiter interrupt → interview subgraph (`Send` + three interrupts) → final interrupt
- Postgres checkpointer (`langgraph` schema), org-scoped data, pytest suite

## Architecture

```mermaid
flowchart TD
  start[START] --> eval[candidate_evaluation subgraph]
  eval --> rules[apply_business_rules code scores]
  rules --> route{outcome}
  route --> recPause[interrupt recruiter_decision]
  recPause -->|reject| rejected[finalize rejected]
  recPause -->|advance| interview[interview subgraph]
  interview --> ivRoute{interview_outcome}
  ivRoute --> finalPause[interrupt final_decision]
  finalPause -->|hire| hired[finalize hired]
  finalPause -->|reject| rejected
```

Interview subgraph (Mode A, async written answers):

```mermaid
flowchart LR
  plan[plan_interview] --> approve[interrupt approve_plan]
  approve --> gen[Send generate_round]
  gen --> wait[interrupt await_answers]
  wait --> ev[Send evaluate_round]
  ev --> agg[aggregate_interview code]
  agg --> iv[interrupt interviewer_review]
```

**Rule:** agents emit ratings and evidence. `ScoringService` / `score_interview` emit 0–100 and routing labels.

## Run locally

Postgres on **5433**, Redis **6379**, API **8000**, UI **5173**.

### Full stack (Docker)

Copy `.env.example` → `.env`, set `JWT_SECRET` and `LLM_API_KEY`, then:

```powershell
docker compose up --build
```

Open http://localhost:5173 (nginx proxies `/api` to the API). Resume files live in the `storage` volume shared by `api` and `worker`.

Infra only (host uvicorn + Vite, as before): `docker compose up postgres redis`

### Host processes

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

Tests (needs `recruitops_test` on the same Postgres; compose init creates it on a **fresh** volume):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests -q
```

## Demo path

1. Recruiter: `/register` → create job → open it  
2. Confirm requirements: `POST /api/v1/jobs/{id}/analyze` then `POST .../requirements/confirm` (Swagger)  
3. Candidate: `/register/candidate` with org slug (e.g. `acme`) → upload PDF → apply  
4. Recruiter: evaluate → advance → approve interview plan → wait for answers  
5. Candidate portal: submit answers  
6. Recruiter: interviewer review → hire or reject  

AI panels are labeled **recommendation, not a decision**.

## Not in this repo yet

Phase 8 recruiter assistant (tools), Phase 9 time-travel/admin, Phase 10 **eval harness** (labeled AI quality sets). Docker stack + GitHub Actions CI are in.

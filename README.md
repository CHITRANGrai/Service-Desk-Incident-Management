# DeskFlow — Service Desk Incident & Request Management

A portfolio-ready L1 service desk simulation built with Python, Flask and SQLite. It demonstrates ticket intake, incident/request classification, priority-based SLA targets, queue filtering, escalation, resolution notes, customer feedback and a small knowledge base.

## Features
- Log incidents and service requests received by phone, web, chat or email.
- Classify tickets by category and P1–P4 priority.
- Calculate target resolution times (demo targets: P1 4h, P2 8h, P3 24h, P4 48h).
- View ticket queues, search/filter tickets and see SLA states (within SLA, at risk, breached).
- Assign tickets, move them through Open / In Progress / Escalated / Resolved and record L1/L2/L3 escalation.
- Require resolution notes before closing; optionally capture a 1–5 satisfaction score.
- Browse reusable knowledge articles and check the health endpoint.

## Run locally
Requires Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. The app creates a local SQLite database and seeds clearly fictional demo records on first run.

## Project structure
- `app.py` — Flask routes, SQLite schema, sample data and HTML views.
- `requirements.txt` — Python dependency list.
- `.gitignore` — excludes local database and environment files.

## Suggested demo walkthrough
1. Open the dashboard and inspect sample tickets.
2. Create an incident received through chat or phone.
3. Change its status, analyst and escalation level.
4. Add resolution notes and close it; optionally capture satisfaction.
5. Search the queue and review the knowledge base.

## Operational notes
This is a learning/demo application, not a production ITSM system. SLA durations are illustrative and should be configured to match an organization's contract and support calendar. It does not connect to ServiceNow, BMC Remedy, email, telephony or identity systems. Before production use, add authentication, role-based access, CSRF protection, audit history, input validation, backups, timezone-aware business calendars and secure secret management. Never enter real customer data or passwords.

## Skills demonstrated
Python, Flask, SQLite, CRUD workflows, incident management, service request fulfilment, SLA monitoring, prioritization, escalation, knowledge management and customer service reporting.

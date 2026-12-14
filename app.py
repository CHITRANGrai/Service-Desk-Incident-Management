import json
import os
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, g, request, redirect, url_for, render_template_string, flash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-demo-change-me")
DB_PATH = os.environ.get("DB_PATH") or ("/tmp/service_desk.db" if os.environ.get("VERCEL") else "service_desk.db")
SLA_HOURS = {"P1": 4, "P2": 8, "P3": 24, "P4": 48}
DEMO_NOW = datetime(2026, 12, 14, 16, 0)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
 id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_type TEXT NOT NULL,
 title TEXT NOT NULL, requester TEXT NOT NULL, channel TEXT NOT NULL,
 category TEXT NOT NULL, priority TEXT NOT NULL, status TEXT NOT NULL,
 assigned_to TEXT NOT NULL, description TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 due_at TEXT NOT NULL, resolution TEXT DEFAULT '',
 escalation_level TEXT DEFAULT 'L1', satisfaction INTEGER
);
CREATE TABLE IF NOT EXISTS articles (
 id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
 category TEXT NOT NULL, symptoms TEXT NOT NULL, resolution TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
"""

SAMPLES = [
    ("VPN drops on every reconnect", "A. Sharma", "Phone", "Network", "P1", "Open", "L2", "breached", "Incident", "The client connects, then drops before the desktop loads."),
    ("Payroll login locked after three tries", "R. Iyer", "Chat", "Access", "P1", "In Progress", "L1", "risk", "Incident", "The account is locked. Identity check is still open."),
    ("Checkout API returns 502", "L. Fernandes", "Email", "Software", "P1", "Escalated", "L3", "breached", "Incident", "Shoppers can open the site. Payment calls fail."),
    ("Laptop fan loud after a drop", "M. Singh", "Web", "Hardware", "P1", "Resolved", "L1", "met", "Incident", "The device was dropped and then ran hot."),
    ("New starter needs a headset", "P. Nair", "Phone", "Hardware", "P2", "Open", "L1", "within", "Service Request", "Approved request for a wired headset."),
    ("Office Wi-Fi asks for a password again", "S. Kapoor", "Chat", "Network", "P2", "Open", "L1", "risk", "Incident", "The saved network profile stopped working this morning."),
    ("Shared mailbox missing for one person", "K. Desai", "Email", "Access", "P2", "In Progress", "L1", "within", "Service Request", "The mailbox exists. This person cannot see it."),
    ("Excel add-in will not load", "H. Bose", "Web", "Software", "P2", "In Progress", "L1", "within", "Incident", "Excel opens. The add-in stays disabled."),
    ("Branch site cannot reach the file share", "N. Kulkarni", "Phone", "Network", "P2", "Escalated", "L2", "breached", "Incident", "Other branches are fine. This one times out."),
    ("Dock does not detect the monitor", "A. Joseph", "Chat", "Hardware", "P2", "Resolved", "L1", "met", "Incident", "The laptop screen works. The external monitor stays black."),
    ("Leaver account still has VPN", "T. Menon", "Email", "Access", "P2", "Resolved", "L1", "met", "Service Request", "Access removal was requested by the manager."),
    ("Printer queue name is wrong", "V. Rao", "Web", "Other", "P2", "Open", "L1", "within", "Service Request", "Jobs go to a printer on another floor."),
    ("Outlook search returns nothing", "D. Shah", "Phone", "Software", "P3", "Open", "L1", "within", "Incident", "Mail arrives. Search stays empty."),
    ("Guest Wi-Fi page does not load", "F. D'Souza", "Email", "Network", "P3", "Open", "L1", "within", "Incident", "The guest network connects and then shows a blank page."),
    ("Contractor needs badge access", "G. Pillai", "Chat", "Access", "P3", "In Progress", "L1", "within", "Service Request", "The badge was printed. The door group is not on it."),
    ("Second monitor flickers", "J. Banerjee", "Web", "Hardware", "P3", "In Progress", "L1", "risk", "Incident", "The flicker started after a cable was swapped."),
    ("Admin rights requested for a build tool", "C. Reddy", "Phone", "Access", "P3", "Escalated", "L2", "breached", "Service Request", "The manager approved it. The tool still asks for an admin."),
    ("Teams camera is black", "E. Thomas", "Chat", "Software", "P3", "Resolved", "L1", "met", "Incident", "The camera works in the browser and not in Teams."),
    ("VPN works, intranet does not", "B. Chawla", "Email", "Network", "P3", "Resolved", "L1", "met", "Incident", "The tunnel is up. Internal pages time out."),
    ("Spare charger request", "O. Ghosh", "Web", "Hardware", "P3", "Open", "L1", "within", "Service Request", "The current charger cuts out when the cable moves."),
    ("How do I forward a shared inbox", "Y. Patil", "Chat", "Other", "P4", "Open", "L1", "within", "Service Request", "The person wants a rule, not a new mailbox."),
    ("Keyboard letter sticks", "Z. Qureshi", "Phone", "Hardware", "P4", "In Progress", "L1", "within", "Incident", "One key repeats. An external keyboard is fine."),
    ("Old laptop ready for pickup", "W. Das", "Email", "Hardware", "P4", "Resolved", "L1", "met", "Service Request", "The device was wiped and logged."),
    ("Map a drive after the office move", "U. Bhatt", "Web", "Network", "P4", "Resolved", "L1", "met", "Service Request", "The old path was retired with the move."),
    ("Read-only access to a project folder", "S. Iqbal", "Chat", "Access", "P4", "Open", "L1", "within", "Service Request", "The folder exists. This person can see the parent only."),
    ("Loaner laptop has the wrong image", "R. Kaur", "Phone", "Hardware", "P4", "Escalated", "L2", "breached", "Incident", "The image is for another team. Apps they need are missing."),
]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
        g.db.commit()
    return g.db


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def clock_pair(priority, sla_state):
    hours = SLA_HOURS[priority]
    if sla_state == "breached":
        due = DEMO_NOW - timedelta(hours=2)
    elif sla_state == "risk":
        due = DEMO_NOW + timedelta(minutes=30)
    elif sla_state == "met":
        due = DEMO_NOW - timedelta(days=1)
    else:
        due = DEMO_NOW + timedelta(hours=5)
    return due - timedelta(hours=hours), due


def seed():
    conn = db()
    if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0:
        for title, requester, channel, category, priority, status, level, sla_state, kind, description in SAMPLES:
            created, due = clock_pair(priority, sla_state)
            resolution = ""
            satisfaction = None
            if status == "Resolved":
                resolution = "Wrote the cause, the fix, and a customer update before closing."
                satisfaction = 4
            conn.execute(
                """INSERT INTO tickets
                (ticket_type,title,requester,channel,category,priority,status,assigned_to,description,created_at,updated_at,due_at,resolution,escalation_level,satisfaction)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    kind, title, requester, channel, category, priority, status,
                    "Service Desk" if level == "L1" else "Next level",
                    description,
                    created.isoformat(timespec="minutes"),
                    DEMO_NOW.isoformat(timespec="minutes"),
                    due.isoformat(timespec="minutes"),
                    resolution, level, satisfaction,
                ),
            )
    if conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO articles(title,category,symptoms,resolution,updated_at) VALUES(?,?,?,?,?)",
            [
                ("Basic VPN checks", "Network", "VPN client cannot establish a connection.", "Confirm internet access, verify credentials and MFA, check the service status, then capture the exact error before escalation.", DEMO_NOW.isoformat(timespec="minutes")),
                ("Account unlock procedure", "Access", "User is locked out after repeated sign-in attempts.", "Verify the requester using the approved identity process, follow the unlock workflow, and never request or record passwords.", DEMO_NOW.isoformat(timespec="minutes")),
                ("What a customer update must say", "Other", "The case is ready to close or the customer is waiting.", "Say what happened, what we did, and what the customer should do next. Do not paste a raw log.", DEMO_NOW.isoformat(timespec="minutes")),
            ],
        )
    conn.commit()


def ticket_sla(row):
    if row["status"] == "Resolved":
        return "Met / closed"
    due = datetime.fromisoformat(row["due_at"])
    remaining = due - DEMO_NOW
    if remaining.total_seconds() < 0:
        return "Breached"
    if remaining.total_seconds() < 3600:
        return "At risk"
    return "Within SLA"


def as_public(row):
    return {
        "id": row["id"],
        "code": f"SD-{row['id']:04d}",
        "title": row["title"],
        "requester": row["requester"],
        "channel": row["channel"],
        "category": row["category"],
        "priority": row["priority"],
        "status": row["status"],
        "sla": ticket_sla(row),
        "type": row["ticket_type"],
    }


BASE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DeskFlow | Service Desk</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{{ url_for('static', filename='desk.css') }}">
</head><body>
<div class="top"><div class="brand">DeskFlow <span>/ Service Desk</span></div>
<nav><a href="{{ url_for('index') }}">Queue</a><a href="{{ url_for('new_ticket') }}">New ticket</a><a href="{{ url_for('articles') }}">Knowledge base</a></nav></div>
<main class="wrap">{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="msg">{{ m }}</div>{% endfor %}{% endwith %}{{ content|safe }}</main>
<footer>Fictional queue. Demo clock is 14 Dec 2026, 16:00. Not connected to ServiceNow.</footer>
</body></html>
"""


def page(content, **context):
    return render_template_string(BASE, content=render_template_string(content, **context))


@app.route("/")
def index():
    seed()
    rows = db().execute("SELECT * FROM tickets ORDER BY id").fetchall()
    payload = json.dumps([as_public(row) for row in rows]).replace("<", "\\u003c")
    body = """
    <h1>Service desk queue</h1>
    <p class="muted">26 fictional tickets on a fixed clock. Click a bar to filter the queue. A ticket still cannot close without resolution notes.</p>
    <div id="kpis" class="cards"></div>
    <div class="chart-grid">
      <section class="panel"><h2>Priority</h2><div id="by-priority" class="bars"></div></section>
      <section class="panel"><h2>Channel</h2><div id="by-channel" class="bars"></div></section>
      <section class="panel"><h2>SLA on the demo clock</h2><div id="by-sla" class="bars"></div></section>
      <section class="panel"><h2>Status</h2><div id="by-status" class="bars"></div></section>
    </div>
    <section class="panel queue">
      <div class="toolbar">
        <input id="q" placeholder="Search title, requester, category" aria-label="Search tickets">
        <button type="button" id="clear" class="secondary">Clear filters</button>
      </div>
      <p id="reading" class="muted"></p>
      <div id="table"></div>
    </section>
    <script id="queue-data" type="application/json">{{ payload|safe }}</script>
    <script src="{{ url_for('static', filename='desk.js') }}"></script>
    """
    return page(body, payload=payload)


@app.route("/tickets/new", methods=["GET", "POST"])
def new_ticket():
    seed()
    if request.method == "POST":
        form = request.form
        required = ["ticket_type", "title", "requester", "channel", "category", "priority", "description"]
        if any(not form.get(key, "").strip() for key in required):
            flash("Please complete all required fields.")
            return redirect(url_for("new_ticket"))
        priority = form["priority"]
        if priority not in SLA_HOURS:
            priority = "P3"
        created = DEMO_NOW
        due = created + timedelta(hours=SLA_HOURS[priority])
        cursor = db().execute(
            """INSERT INTO tickets(ticket_type,title,requester,channel,category,priority,status,assigned_to,description,created_at,updated_at,due_at)
            VALUES(?,?,?,?,?,?, 'Open','Service Desk',?,?,?,?)""",
            (
                form["ticket_type"].strip(), form["title"].strip(), form["requester"].strip(),
                form["channel"].strip(), form["category"].strip(), priority, form["description"].strip(),
                created.isoformat(timespec="minutes"), created.isoformat(timespec="minutes"), due.isoformat(timespec="minutes"),
            ),
        )
        db().commit()
        flash(f"Ticket SD-{cursor.lastrowid:04d} created.")
        return redirect(url_for("ticket_detail", ticket_id=cursor.lastrowid))
    body = """
    <h1>Create a ticket</h1>
    <p class="muted">Record the channel, the priority, and what the customer already tried.</p>
    <div class="sla-tiles">
      <div><span class="muted">P1</span><strong>4h</strong></div>
      <div><span class="muted">P2</span><strong>8h</strong></div>
      <div><span class="muted">P3</span><strong>24h</strong></div>
      <div><span class="muted">P4</span><strong>48h</strong></div>
    </div>
    <div class="panel"><form method="post">
    <div class="grid">
      <div><label>Type</label><select name="ticket_type"><option>Incident</option><option>Service Request</option></select></div>
      <div><label>Requester</label><input name="requester" required placeholder="Name"></div>
      <div><label>Channel</label><select name="channel"><option>Phone</option><option>Web</option><option>Chat</option><option>Email</option></select></div>
      <div><label>Category</label><select name="category"><option>Hardware</option><option>Software</option><option>Network</option><option>Access</option><option>Other</option></select></div>
      <div><label>Priority</label><select name="priority"><option>P1</option><option selected>P2</option><option>P3</option><option>P4</option></select></div>
      <div><label>Short description</label><input name="title" required placeholder="One line the customer would recognize"></div>
    </div>
    <label>What they said, and what you already tried</label><textarea name="description" required></textarea>
    <button>Create ticket</button></form></div>"""
    return page(body)


@app.route("/tickets/<int:ticket_id>", methods=["GET", "POST"])
def ticket_detail(ticket_id):
    seed()
    row = db().execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
    if not row:
        return "Ticket not found", 404
    if request.method == "POST":
        form = request.form
        status = form.get("status", row["status"])
        if status not in ["Open", "In Progress", "Escalated", "Resolved"]:
            status = row["status"]
        resolution = form.get("resolution", "").strip()
        if status == "Resolved" and not resolution:
            flash("Add resolution notes before closing a ticket.")
            return redirect(url_for("ticket_detail", ticket_id=ticket_id))
        level = form.get("escalation_level", "L1")
        if level not in ["L1", "L2", "L3"]:
            level = "L1"
        satisfaction = int(form["satisfaction"]) if form.get("satisfaction", "").isdigit() else None
        db().execute(
            """UPDATE tickets SET status=?,assigned_to=?,escalation_level=?,resolution=?,satisfaction=?,updated_at=? WHERE id=?""",
            (
                status,
                form.get("assigned_to", "Service Desk").strip() or "Service Desk",
                level,
                resolution,
                satisfaction,
                DEMO_NOW.isoformat(timespec="minutes"),
                ticket_id,
            ),
        )
        db().commit()
        flash("Ticket updated.")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))
    body = """
    <h1>SD-{{ '%04d'|format(t['id']) }} · {{ t['title'] }}</h1>
    <p class="muted">{{ t['ticket_type'] }} · {{ t['priority'] }} · {{ sla }} · due {{ t['due_at'] }}</p>
    <div class="panel">
      <div class="grid">
        <div><b>Requester</b><p>{{ t['requester'] }}</p></div>
        <div><b>Channel</b><p>{{ t['channel'] }}</p></div>
        <div><b>Category</b><p>{{ t['category'] }}</p></div>
        <div><b>Escalation</b><p>{{ t['escalation_level'] }}</p></div>
      </div>
      <b>What the customer reported</b><p>{{ t['description'] }}</p>
      <form method="post"><div class="grid">
        <div><label>Status</label><select name="status">{% for s in ['Open','In Progress','Escalated','Resolved'] %}<option {% if t['status']==s %}selected{% endif %}>{{ s }}</option>{% endfor %}</select></div>
        <div><label>Assigned group</label><input name="assigned_to" value="{{ t['assigned_to'] }}"></div>
        <div><label>Escalation level</label><select name="escalation_level">{% for s in ['L1','L2','L3'] %}<option {% if t['escalation_level']==s %}selected{% endif %}>{{ s }}</option>{% endfor %}</select></div>
        <div><label>Satisfaction (1–5)</label><select name="satisfaction"><option value="">Not collected</option>{% for n in range(1,6) %}<option value="{{ n }}" {% if t['satisfaction']==n %}selected{% endif %}>{{ n }}</option>{% endfor %}</select></div>
      </div>
      <label>Resolution notes. Required before Resolved.</label>
      <textarea name="resolution">{{ t['resolution'] }}</textarea>
      <button>Save ticket update</button></form>
    </div>
    <p><a href="{{ url_for('index') }}">Back to the queue</a></p>"""
    return page(body, t=row, sla=ticket_sla(row))


@app.route("/knowledge")
def articles():
    seed()
    rows = db().execute("SELECT * FROM articles ORDER BY category, title").fetchall()
    body = """<h1>Knowledge base</h1><p class="muted">Articles a ticket can point at. The queue does not invent a step that is not written here.</p>
    {% for a in rows %}<div class="panel"><span class="tag">{{ a['category'] }}</span><h2>{{ a['title'] }}</h2><b>Symptoms</b><p>{{ a['symptoms'] }}</p><b>What to tell them</b><p>{{ a['resolution'] }}</p></div>{% endfor %}"""
    return page(body, rows=rows)


@app.route("/health")
def health():
    return {"status": "ok", "application": "DeskFlow Service Desk", "database": "sqlite"}


if __name__ == "__main__":
    with app.app_context():
        seed()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))

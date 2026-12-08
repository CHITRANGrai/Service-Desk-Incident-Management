import os
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, g, request, redirect, url_for, render_template_string, flash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-demo-change-me")
DB_PATH = os.environ.get("DB_PATH", "service_desk.db")
SLA_HOURS = {"P1": 4, "P2": 8, "P3": 24, "P4": 48}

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

def seed():
    conn = db()
    if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 0:
        now = datetime.now()
        samples = [
            ("Incident", "Unable to connect to VPN", "A. Sharma", "Phone", "Network", "P2", "In Progress", "Service Desk", "User receives a connection error when accessing the corporate VPN.", now - timedelta(hours=2)),
            ("Service Request", "Request access to CRM", "R. Kumar", "Email", "Access", "P3", "Open", "Service Desk", "New starter requires approved CRM access.", now - timedelta(hours=5)),
            ("Incident", "Laptop running slowly", "M. Singh", "Chat", "Hardware", "P4", "Resolved", "Desktop Support", "Device performance has degraded during normal office work.", now - timedelta(days=2)),
        ]
        for typ,title,user,channel,cat,priority,status,assignee,desc,created in samples:
            due = created + timedelta(hours=SLA_HOURS[priority])
            conn.execute("""INSERT INTO tickets
            (ticket_type,title,requester,channel,category,priority,status,assigned_to,description,created_at,updated_at,due_at,resolution,escalation_level)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (typ,title,user,channel,cat,priority,status,assignee,desc,created.isoformat(timespec="minutes"),now.isoformat(timespec="minutes"),due.isoformat(timespec="minutes"),"Restarted device and confirmed normal performance." if status=="Resolved" else "","L1"))
    if conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 0:
        conn.executemany("INSERT INTO articles(title,category,symptoms,resolution,updated_at) VALUES(?,?,?,?,?)", [
            ("Basic VPN checks","Network","VPN client cannot establish a connection.","Confirm internet access, verify credentials and MFA, check the service status, then capture the exact error before escalation.",datetime.now().isoformat(timespec="minutes")),
            ("Account unlock procedure","Access","User is locked out after repeated sign-in attempts.","Verify the requester using the approved identity process, follow the organization's unlock workflow, and never request or record passwords.",datetime.now().isoformat(timespec="minutes")),
        ])
    conn.commit()

def ticket_sla(row):
    if row["status"] == "Resolved":
        return "Met / closed"
    due = datetime.fromisoformat(row["due_at"])
    remaining = due - datetime.now()
    if remaining.total_seconds() < 0:
        return "Breached"
    if remaining.total_seconds() < 3600:
        return "At risk"
    return "Within SLA"

BASE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DeskFlow | Service Desk</title><style>
:root{font-family:Inter,Segoe UI,Arial,sans-serif;color:#182235;background:#f4f7fb}*{box-sizing:border-box}
body{margin:0}.top{background:#14233b;color:white;padding:18px max(22px,calc((100% - 1120px)/2));display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
.top a{color:#dce8ff;text-decoration:none;margin-right:15px}.wrap{max-width:1120px;margin:28px auto;padding:0 18px}
h1{font-size:27px;margin:0 0 8px}.muted{color:#65748b}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin:22px 0}
.card,.panel{background:white;border:1px solid #e2e8f0;border-radius:12px;padding:17px;box-shadow:0 3px 12px #1c35500a}
.num{font-size:27px;font-weight:700;margin-top:8px}.panel{margin:16px 0;overflow:auto}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:12px 9px;border-bottom:1px solid #edf1f6;vertical-align:top}th{color:#526176;background:#f8fafc}
a{color:#2457a6}input,select,textarea{width:100%;padding:10px;border:1px solid #ccd5e1;border-radius:7px;margin:5px 0 13px;font:inherit}
textarea{min-height:90px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
button,.btn{background:#2457a6;color:white;border:0;border-radius:7px;padding:10px 14px;text-decoration:none;cursor:pointer;display:inline-block}
.secondary{background:#e8eef8;color:#1d3f73}.tag{padding:4px 7px;border-radius:6px;background:#edf2fa;white-space:nowrap}
form.inline{display:inline}.msg{background:#e9f7ef;padding:10px;border-radius:7px;margin:10px 0}
label{font-size:13px;font-weight:650;color:#34445b}footer{padding:25px;text-align:center;color:#77849a;font-size:12px}
</style></head><body><div class="top"><strong>DeskFlow <span style="font-weight:400">/ Service Desk</span></strong>
<nav><a href="{{ url_for('index') }}">Dashboard</a><a href="{{ url_for('new_ticket') }}">New ticket</a><a href="{{ url_for('articles') }}">Knowledge base</a></nav></div>
<main class="wrap">{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="msg">{{m}}</div>{% endfor %}{% endwith %}{{ content|safe }}</main>
<footer>Portfolio demonstration · Sample data only · Not connected to a production ITSM platform</footer></body></html>
"""

def page(content, **context):
    return render_template_string(BASE, content=render_template_string(content, **context))

@app.route("/")
def index():
    seed()
    rows = db().execute("SELECT * FROM tickets ORDER BY created_at DESC").fetchall()
    counts = {s: db().execute("SELECT COUNT(*) FROM tickets WHERE status=?", (s,)).fetchone()[0] for s in ["Open","In Progress","Resolved"]}
    breached = sum(ticket_sla(r) in ("Breached","At risk") for r in rows)
    body = """
    <h1>Service desk dashboard</h1><p class="muted">Track incidents, service requests, SLA health and escalations in one place.</p>
    <div class="cards"><div class="card">Open tickets<div class="num">{{counts['Open']}}</div></div>
    <div class="card">In progress<div class="num">{{counts['In Progress']}}</div></div>
    <div class="card">Resolved<div class="num">{{counts['Resolved']}}</div></div>
    <div class="card">SLA at risk / breached<div class="num">{{breached}}</div></div></div>
    <div class="panel"><h2>Ticket queue</h2><form method="get" class="grid"><div><label>Search</label><input name="q" value="{{q}}" placeholder="Ticket, requester, category"></div><div><label>Status</label><select name="status"><option value="">All statuses</option>{% for s in ['Open','In Progress','Escalated','Resolved'] %}<option {% if status==s %}selected{% endif %}>{{s}}</option>{% endfor %}</select></div><div style="align-self:end"><button>Filter tickets</button></div></form>
    <table><tr><th>ID / title</th><th>Type</th><th>Requester</th><th>Priority</th><th>Status</th><th>SLA</th><th>Owner</th></tr>
    {% for t in rows %}<tr><td><a href="{{url_for('ticket_detail',ticket_id=t['id'])}}">SD-{{'%04d'|format(t['id'])}} · {{t['title']}}</a></td><td>{{t['ticket_type']}}</td><td>{{t['requester']}}</td><td><span class="tag">{{t['priority']}}</span></td><td>{{t['status']}}</td><td>{{sla[t['id']]}}</td><td>{{t['assigned_to']}}</td></tr>{% else %}<tr><td colspan="7">No tickets match this filter.</td></tr>{% endfor %}</table></div>"""
    q, status = request.args.get("q","").strip(), request.args.get("status","")
    filtered = [r for r in rows if (not q or q.lower() in " ".join(str(r[k]) for k in ["title","requester","category","description"]).lower()) and (not status or r["status"]==status)]
    return page(body, counts=counts, breached=breached, rows=filtered, sla={r["id"]:ticket_sla(r) for r in filtered}, q=q, status=status)

@app.route("/tickets/new", methods=["GET","POST"])
def new_ticket():
    if request.method == "POST":
        f = request.form
        required = ["ticket_type","title","requester","channel","category","priority","description"]
        if any(not f.get(k,"").strip() for k in required):
            flash("Please complete all required fields.")
            return redirect(url_for("new_ticket"))
        now = datetime.now()
        due = now + timedelta(hours=SLA_HOURS[f["priority"]])
        cur = db().execute("""INSERT INTO tickets(ticket_type,title,requester,channel,category,priority,status,assigned_to,description,created_at,updated_at,due_at)
        VALUES(?,?,?,?,?,?, 'Open','Service Desk',?,?,?,?)""",
        tuple(f[k].strip() for k in required[:6]) + (f["description"].strip(), now.isoformat(timespec="minutes"), now.isoformat(timespec="minutes"), due.isoformat(timespec="minutes")))
        db().commit()
        flash(f"Ticket SD-{cur.lastrowid:04d} created successfully.")
        return redirect(url_for("ticket_detail",ticket_id=cur.lastrowid))
    body = """
    <h1>Create a ticket</h1><p class="muted">Record the user's issue or request and capture the support channel.</p><div class="panel"><form method="post">
    <div class="grid"><div><label>Type</label><select name="ticket_type"><option>Incident</option><option>Service Request</option></select></div>
    <div><label>Requester</label><input name="requester" required placeholder="User name"></div>
    <div><label>Contact channel</label><select name="channel"><option>Phone</option><option>Web</option><option>Chat</option><option>Email</option></select></div>
    <div><label>Category</label><select name="category"><option>Hardware</option><option>Software</option><option>Network</option><option>Access</option><option>Other</option></select></div>
    <div><label>Priority</label><select name="priority"><option>P1</option><option selected>P2</option><option>P3</option><option>P4</option></select></div>
    <div><label>Short description</label><input name="title" required placeholder="Brief issue summary"></div></div>
    <label>Description / troubleshooting already performed</label><textarea name="description" required></textarea><button>Create ticket</button></form></div>"""
    return page(body)

@app.route("/tickets/<int:ticket_id>", methods=["GET","POST"])
def ticket_detail(ticket_id):
    row = db().execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
    if not row:
        return "Ticket not found", 404
    if request.method == "POST":
        f=request.form
        status=f.get("status",row["status"])
        if status not in ["Open","In Progress","Escalated","Resolved"]:
            status=row["status"]
        resolution=f.get("resolution","").strip()
        if status=="Resolved" and not resolution:
            flash("Add resolution notes before closing a ticket.")
            return redirect(url_for("ticket_detail",ticket_id=ticket_id))
        db().execute("""UPDATE tickets SET status=?,assigned_to=?,escalation_level=?,resolution=?,satisfaction=?,updated_at=? WHERE id=?""",
        (status,f.get("assigned_to","Service Desk").strip() or "Service Desk",f.get("escalation_level","L1"),resolution,int(f["satisfaction"]) if f.get("satisfaction") else None,datetime.now().isoformat(timespec="minutes"),ticket_id))
        db().commit()
        flash("Ticket updated.")
        return redirect(url_for("ticket_detail",ticket_id=ticket_id))
    body = """
    <h1>SD-{{'%04d'|format(t['id'])}} · {{t['title']}}</h1><p class="muted">{{t['ticket_type']}} · Created {{t['created_at']}}</p>
    <div class="panel"><div class="grid"><div><b>Requester</b><p>{{t['requester']}}</p></div><div><b>Channel</b><p>{{t['channel']}}</p></div><div><b>Category</b><p>{{t['category']}}</p></div><div><b>Priority / SLA</b><p>{{t['priority']}} · {{sla}}</p></div></div><b>Description</b><p>{{t['description']}}</p>
    <form method="post"><div class="grid"><div><label>Status</label><select name="status">{% for s in ['Open','In Progress','Escalated','Resolved'] %}<option {% if t['status']==s %}selected{% endif %}>{{s}}</option>{% endfor %}</select></div>
    <div><label>Assigned group / analyst</label><input name="assigned_to" value="{{t['assigned_to']}}"></div><div><label>Escalation level</label><select name="escalation_level">{% for s in ['L1','L2','L3'] %}<option {% if t['escalation_level']==s %}selected{% endif %}>{{s}}</option>{% endfor %}</select></div>
    <div><label>Customer satisfaction (1–5)</label><select name="satisfaction"><option value="">Not collected</option>{% for n in range(1,6) %}<option value="{{n}}" {% if t['satisfaction']==n %}selected{% endif %}>{{n}}</option>{% endfor %}</select></div></div>
    <label>Resolution / work notes</label><textarea name="resolution">{{t['resolution']}}</textarea><button>Save ticket update</button></form></div><a href="{{url_for('index')}}">← Back to dashboard</a>"""
    return page(body,t=row,sla=ticket_sla(row))

@app.route("/knowledge")
def articles():
    rows=db().execute("SELECT * FROM articles ORDER BY category,title").fetchall()
    body="""<h1>Knowledge base</h1><p class="muted">Reusable L1 troubleshooting guidance and safe escalation practices.</p>
    {% for a in rows %}<div class="panel"><span class="tag">{{a['category']}}</span><h2>{{a['title']}}</h2><b>Symptoms</b><p>{{a['symptoms']}}</p><b>Suggested resolution</b><p>{{a['resolution']}}</p><small class="muted">Updated {{a['updated_at']}}</small></div>{% endfor %}"""
    return page(body,rows=rows)

@app.route("/health")
def health():
    return {"status":"ok","application":"DeskFlow Service Desk","database":"sqlite"}

if __name__ == "__main__":
    with app.app_context():
        seed()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", host="127.0.0.1", port=int(os.environ.get("PORT",5000)))

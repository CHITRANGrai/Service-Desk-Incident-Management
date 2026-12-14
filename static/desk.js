const dataNode = document.querySelector("#queue-data");
if (dataNode) {
  const tickets = JSON.parse(dataNode.textContent);
  const esc = (value) => String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const filters = { priority: "", channel: "", sla: "", status: "", q: "" };
  const order = {
    priority: ["P1", "P2", "P3", "P4"],
    channel: ["Phone", "Web", "Chat", "Email"],
    sla: ["Breached", "At risk", "Within SLA", "Met / closed"],
    status: ["Open", "In Progress", "Escalated", "Resolved"],
  };
  const tone = {
    P1: "p1", P2: "p2", P3: "p3", P4: "p4",
    Breached: "breached", "At risk": "risk", "Within SLA": "within", "Met / closed": "met",
    Open: "open", "In Progress": "progress", Escalated: "escalated", Resolved: "resolved",
  };

  function matches(ticket, except) {
    const q = filters.q.trim().toLowerCase();
    const hay = `${ticket.title} ${ticket.requester} ${ticket.category} ${ticket.type}`.toLowerCase();
    if (q && !hay.includes(q)) return false;
    if (except !== "priority" && filters.priority && ticket.priority !== filters.priority) return false;
    if (except !== "channel" && filters.channel && ticket.channel !== filters.channel) return false;
    if (except !== "sla" && filters.sla && ticket.sla !== filters.sla) return false;
    if (except !== "status" && filters.status && ticket.status !== filters.status) return false;
    return true;
  }

  function drawBars(mountId, key) {
    const mount = document.querySelector(mountId);
    const rows = tickets.filter((ticket) => matches(ticket, key));
    const max = Math.max(1, ...order[key].map((label) => rows.filter((ticket) => ticket[key] === label).length));
    mount.replaceChildren();
    order[key].forEach((label) => {
      const count = rows.filter((ticket) => ticket[key] === label).length;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "bar-btn";
      button.setAttribute("aria-pressed", filters[key] === label ? "true" : "false");
      button.innerHTML = `<span>${label}</span><span class="track"><span class="fill ${tone[label] || ""}" style="width:${(count / max) * 100}%"></span></span><span class="count">${count}</span>`;
      button.addEventListener("click", () => {
        filters[key] = filters[key] === label ? "" : label;
        render();
      });
      mount.append(button);
    });
  }

  function render() {
    const shown = tickets.filter((ticket) => matches(ticket, ""));
    const open = shown.filter((ticket) => ticket.status === "Open").length;
    const progress = shown.filter((ticket) => ticket.status === "In Progress").length;
    const escalated = shown.filter((ticket) => ticket.status === "Escalated").length;
    const breached = shown.filter((ticket) => ticket.sla === "Breached").length;
    document.querySelector("#kpis").innerHTML = [
      ["Open", open],
      ["In progress", progress],
      ["Escalated", escalated],
      ["Breached", breached],
    ].map(([label, value]) => `<div class="card"><div class="muted">${label}</div><div class="num">${value}</div></div>`).join("");
    drawBars("#by-priority", "priority");
    drawBars("#by-channel", "channel");
    drawBars("#by-sla", "sla");
    drawBars("#by-status", "status");
    const bits = [];
    if (filters.priority) bits.push(filters.priority);
    if (filters.channel) bits.push(filters.channel);
    if (filters.sla) bits.push(filters.sla);
    if (filters.status) bits.push(filters.status);
    const slice = bits.length ? bits.join(" · ") : "All tickets";
    document.querySelector("#reading").textContent = `${slice}: ${shown.length} of ${tickets.length}. ${breached} breached on the demo clock. Resolved tickets read Met / closed once notes are saved.`;
    const table = document.querySelector("#table");
    const head = "<table><tr><th>Ticket</th><th>Requester</th><th>Priority</th><th>Channel</th><th>Status</th><th>SLA</th></tr>";
    const body = shown.map((ticket) => `<tr>
      <td><a href="/tickets/${Number(ticket.id)}">${esc(ticket.code)}</a><div>${esc(ticket.title)}</div></td>
      <td>${esc(ticket.requester)}<div class="muted">${esc(ticket.category)}</div></td>
      <td><span class="tag ${tone[ticket.priority] || ""}">${esc(ticket.priority)}</span></td>
      <td>${esc(ticket.channel)}</td>
      <td>${esc(ticket.status)}</td>
      <td><span class="tag ${tone[ticket.sla] || ""}">${esc(ticket.sla)}</span></td>
    </tr>`).join("");
    table.innerHTML = shown.length ? head + body + "</table>" : "<p>No tickets match this slice.</p>";
  }

  document.querySelector("#q").addEventListener("input", (event) => {
    filters.q = event.target.value;
    render();
  });
  document.querySelector("#clear").addEventListener("click", () => {
    filters.priority = filters.channel = filters.sla = filters.status = filters.q = "";
    document.querySelector("#q").value = "";
    render();
  });
  render();
}

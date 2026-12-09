async function getJSON(url) {

    const response = await fetch(url, {
        cache: "no-store"
    });

    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }

    return response.json();

}


function setText(id, value) {

    document.getElementById(id).textContent = value ?? "--";

}


function formatKST(value) {

    if (!value) return "--";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "--";

    return new Intl.DateTimeFormat("ko-KR", {
        timeZone: "Asia/Seoul",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    }).format(date);

}


function createCell(value, color = "") {

    const cell = document.createElement("td");

    cell.textContent = value ?? "--";
    cell.className = color;

    return cell;

}


function showTableMessage(message) {

    const tbody = document.getElementById("incident-table-body");

    tbody.replaceChildren();

    const row = document.createElement("tr");
    const cell = createCell(message, "text-muted");

    cell.colSpan = 8;

    row.appendChild(cell);
    tbody.appendChild(row);

}


// =========================
// INCIDENT DETAIL
// =========================

function showIncidentDetail(incident) {

    const container = document.getElementById("incident-detail");

    container.replaceChildren();
    container.className = "detail-list";

    const fields = [
        ["Incident ID", incident.incident_id],
        ["Signal ID", incident.signal_id],
        ["Error Code", incident.error_code],
        ["Failure Layer", incident.failure_layer],
        ["Severity", incident.severity],
        ["Status", incident.status],
        ["Detected At", formatKST(incident.detected_at)],
        ["Recovered At", formatKST(incident.recovered_at)],
        ["Description", incident.description]
    ];

    fields.forEach(([label, value]) => {

        const row = document.createElement("div");
        row.className = "detail-row";

        const name = document.createElement("span");
        name.className = "text-muted";
        name.textContent = label;

        const content = document.createElement("span");
        content.textContent = value ?? "--";

        row.append(name, content);
        container.appendChild(row);

    });

    loadResponseHistory(incident.incident_id);

}


// =========================
// INCIDENT TABLE
// =========================

function renderIncidents(incidents) {

    const tbody = document.getElementById("incident-table-body");

    tbody.replaceChildren();

    if (incidents.length === 0) {

        showTableMessage("감지된 LIVE 장애 기록이 없습니다.");

        return;

    }

    incidents.forEach(incident => {

        const row = document.createElement("tr");

        const severityColors = {
            HIGH: "text-danger",
            MEDIUM: "text-warning",
            LOW: "text-primary"
        };

        row.appendChild(
            createCell(incident.incident_id)
        );

        row.appendChild(
            createCell(incident.error_code)
        );

        row.appendChild(
            createCell(incident.failure_layer)
        );

        row.appendChild(
            createCell(
                incident.severity,
                severityColors[incident.severity] || ""
            )
        );

        row.appendChild(
            createCell(
                incident.status,
                incident.status === "OPEN"
                    ? "text-danger"
                    : "text-success"
            )
        );

        row.appendChild(
            createCell(formatKST(incident.detected_at))
        );

        row.appendChild(
            createCell(formatKST(incident.recovered_at))
        );

        const actionCell = document.createElement("td");

        const button = document.createElement("button");

        button.type = "button";
        button.className = "button";
        button.textContent = "View";

        button.addEventListener("click", () => {

            showIncidentDetail(incident);

        });

        actionCell.appendChild(button);
        row.appendChild(actionCell);

        tbody.appendChild(row);

    });

}


// =========================
// LOAD INCIDENT DATA
// =========================

async function loadIncidents() {

    const button = document.getElementById("refresh-incidents");

    button.disabled = true;
    button.textContent = "Loading...";

    try {

        const [metrics, data] = await Promise.all([
            getJSON("/api/monitor/metrics"),
            getJSON("/api/monitor/incidents")
        ]);

        setText("total-incidents", metrics.total_incidents);
        setText("open-incidents", metrics.open_incidents);
        setText("resolved-incidents", metrics.resolved_incidents);
        setText("failed-requests", metrics.failed_requests);

        setText("incident-count", `${data.count} Incidents`);

        const openElement = document.getElementById("open-incidents");

        openElement.className = metrics.open_incidents > 0
            ? "card-value text-danger"
            : "card-value text-success";

        renderIncidents(data.incidents);

        document.getElementById("incident-detail").className = "empty-state";
        setText("incident-detail", "장애 기록을 선택해 주세요.");

        document.getElementById("response-history").className = "empty-state";
        setText("response-history", "장애 대응 및 복구 기록이 표시됩니다.");

    } catch (error) {

        setText("total-incidents", "--");
        setText("open-incidents", "--");
        setText("resolved-incidents", "--");
        setText("failed-requests", "--");
        setText("incident-count", "--");

        showTableMessage("장애 기록 조회에 실패했습니다.");

        document.getElementById("incident-detail").className = "empty-state";
        setText("incident-detail", "상세 정보 조회 불가");

        document.getElementById("response-history").className = "empty-state";
        setText("response-history", "대응 기록 조회 불가");

    } finally {

        button.disabled = false;
        button.textContent = "Refresh";

    }

}


document.getElementById("refresh-incidents")
    .addEventListener("click", loadIncidents);

loadIncidents();

// =========================
// RESPONSE HISTORY
// =========================

async function loadResponseHistory(incidentId) {

    delete document.getElementById("response-history").dataset.incidentId;

    const container = document.getElementById("response-history");

    container.dataset.incidentId = String(incidentId);
    container.className = "empty-state";
    container.textContent = "대응 이력 조회 중";

    try {

        const data = await getJSON(
            `/api/monitor/incidents/${incidentId}`
        );

        if (container.dataset.incidentId !== String(incidentId)) {
            return;
        }

        const actions = data.response_actions;

        container.replaceChildren();

        if (actions.length === 0) {

            container.textContent = "저장된 대응 이력이 없습니다.";
            return;

        }

        container.className = "response-timeline";

        actions.forEach(action => {

            const item = document.createElement("div");
            item.className = "timeline-item";

            const heading = document.createElement("div");
            heading.className = "timeline-heading";

            const title = document.createElement("strong");
            title.textContent = action.action_type;

            const badge = document.createElement("span");

            const colors = {
                SUCCESS: "text-success",
                FAILURE: "text-danger",
                PENDING: "text-warning",
                SKIPPED: "text-muted"
            };

            badge.className =
                `badge ${colors[action.action_result] || "text-muted"}`;

            badge.textContent = action.action_result;

            heading.append(title, badge);

            const description = document.createElement("p");

            description.className = "card-description";
            description.textContent = action.description;

            const time = document.createElement("p");

            time.className = "timeline-time";
            time.textContent = formatKST(action.executed_at) + " KST";

            item.append(heading, description, time);
            container.appendChild(item);

        });

    } catch (error) {

        if (container.dataset.incidentId !== String(incidentId)) {
            return;
        }

        container.className = "empty-state";
        container.textContent = "대응 이력 조회에 실패했습니다.";

    }

}
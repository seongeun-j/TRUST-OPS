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

function createIncidentBadgeCell(value, type) {

    const cell = document.createElement("td");

    const badge = document.createElement("span");

    const colors = {
        HIGH: "danger",
        MEDIUM: "warning",
        LOW: "primary",
        OPEN: "danger",
        RESOLVED: "success"
    };

    badge.className =
        `incident-status-badge ${colors[value] || "neutral"}`;

    badge.textContent = value ?? "--";

    cell.className = `incident-${type}-cell`;

    cell.appendChild(badge);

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

function getRecoveryDuration(incident) {

    if (!incident.detected_at || !incident.recovered_at) {
        return incident.status === "OPEN"
            ? "복구 대기 중"
            : "--";
    }

    const start = new Date(incident.detected_at).getTime();
    const end = new Date(incident.recovered_at).getTime();

    const duration = end - start;

    if (!Number.isFinite(duration) || duration < 0) {
        return "--";
    }

    if (duration < 1000) {
        return `${duration} ms`;
    }

    const seconds = Math.floor(duration / 1000);
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remaining = seconds % 60;

    if (hours > 0) {
        return `${hours}시간 ${minutes}분 ${remaining}초`;
    }

    if (minutes > 0) {
        return `${minutes}분 ${remaining}초`;
    }

    return `${remaining}초`;
}


function showIncidentDetail(incident) {

    const container = document.getElementById("incident-detail");

    container.replaceChildren();
    container.className = "incident-detail-content";

    // 장애 식별 정보
    const header = document.createElement("div");
    header.className = "incident-detail-header";

    const identity = document.createElement("div");

    const label = document.createElement("span");
    label.className = "incident-field-label";
    label.textContent = "INCIDENT ID";

    const title = document.createElement("strong");
    title.className = "incident-detail-id";
    title.textContent = `#${incident.incident_id}`;

    identity.append(label, title);

    // 심각도 및 상태 배지
    const badges = document.createElement("div");
    badges.className = "incident-detail-badges";

    const severity = document.createElement("span");

    const severityColors = {
        HIGH: "text-danger",
        MEDIUM: "text-warning",
        LOW: "text-muted"
    };

    severity.className =
        `badge ${severityColors[incident.severity] || "text-muted"}`;

    severity.textContent = incident.severity ?? "--";

    const status = document.createElement("span");

    const statusColors = {
        OPEN: "text-danger",
        RESOLVED: "text-success"
    };

    status.className =
        `badge ${statusColors[incident.status] || "text-muted"}`;

    status.textContent = incident.status ?? "--";

    badges.append(severity, status);
    header.append(identity, badges);

    // 장애 상세 필드
    const grid = document.createElement("div");
    grid.className = "incident-detail-grid";

    const fields = [
        ["Error Code", incident.error_code],
        ["Failure Layer", incident.failure_layer],
        ["Signal ID", incident.signal_id],
        ["Recovery Duration", getRecoveryDuration(incident)],
        ["Detected At (KST)", formatKST(incident.detected_at)],
        ["Recovered At (KST)", formatKST(incident.recovered_at)]
    ];

    fields.forEach(([label, value]) => {

        const field = document.createElement("div");
        field.className = "incident-detail-field";

        const name = document.createElement("span");
        name.className = "incident-field-label";
        name.textContent = label;

        const content = document.createElement("strong");
        content.className = "incident-field-value";
        content.textContent = value ?? "--";

        field.append(name, content);
        grid.appendChild(field);

    });

    // 장애 설명
    const description = document.createElement("div");
    description.className = "incident-description-box";

    const descriptionLabel = document.createElement("span");
    descriptionLabel.className = "incident-field-label";
    descriptionLabel.textContent = "Description";

    const descriptionText = document.createElement("p");
    descriptionText.textContent = incident.description ?? "--";

    description.append(descriptionLabel, descriptionText);

    container.append(header, grid, description);

    loadResponseHistory(incident.incident_id);

}


// =========================
// INCIDENT TABLE
// =========================

function renderIncidents(incidents) {

    const tbody = document.getElementById("incident-table-body");

    tbody.replaceChildren();

    if (incidents.length === 0) {

        showTableMessage(
            "현재 저장된 LIVE 장애 기록이 없습니다. 장애가 감지되면 이곳에 표시됩니다."
        );

        return;

    }

    incidents.forEach(incident => {

        const row = document.createElement("tr");

        row.appendChild(
            createCell(
                incident.incident_id,
                "incident-id-cell"
            )
        );

        row.appendChild(
            createCell(
                incident.error_code,
                "incident-error-cell"
            )
        );

        row.appendChild(
            createCell(incident.failure_layer)
        );

        row.appendChild(
            createIncidentBadgeCell(
                incident.severity,
                "severity"
            )
        );

        row.appendChild(
            createIncidentBadgeCell(
                incident.status,
                "status"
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
        button.className = "button incident-view-button";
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
// INCIDENT ANALYTICS
// =========================

function renderIncidentChart(
    containerId,
    incidents,
    field,
    categories
) {

    const container = document.getElementById(containerId);

    container.replaceChildren();

    if (incidents.length === 0) {

        const empty = document.createElement("div");
        empty.className = "incident-chart-empty";

        const icon = document.createElement("div");
        icon.className = "incident-empty-icon";
        icon.textContent = "✓";

        const title = document.createElement("strong");
        title.textContent = "No incidents detected";

        const description = document.createElement("p");
        description.textContent = "현재 저장된 LIVE 장애 기록이 없습니다.";

        empty.append(icon, title, description);
        container.appendChild(empty);

        return;

    }

    const total = incidents.length;

    const counts = new Map();

    incidents.forEach(incident => {

        const key = incident[field] ?? "UNKNOWN";

        counts.set(key, (counts.get(key) || 0) + 1);

    });

    const chartCategories = [...categories];

    const knownKeys = new Set(
        categories.map(category => category.key)
    );

    counts.forEach((count, key) => {

        if (!knownKeys.has(key)) {

            chartCategories.push({
                key,
                label: key,
                color: "neutral"
            });

        }

    });

    chartCategories.forEach(category => {

        const count = counts.get(category.key) || 0;
        const percentage = (count / total) * 100;

        const row = document.createElement("div");
        row.className = "incident-bar-row";

        const heading = document.createElement("div");
        heading.className = "incident-bar-heading";

        const label = document.createElement("span");
        label.textContent = category.label;

        const value = document.createElement("strong");
        value.textContent = `${count}건`;

        heading.append(label, value);

        const track = document.createElement("div");
        track.className = "incident-bar-track";

        const bar = document.createElement("div");
        bar.className = `incident-bar-fill ${category.color}`;
        bar.style.width = `${percentage}%`;

        track.title = `${count}건 / ${total}건 (${percentage.toFixed(1)}%)`;

        track.appendChild(bar);

        row.append(heading, track);
        container.appendChild(row);

    });

}


function renderIncidentAnalytics(incidents) {

    renderIncidentChart(
        "severity-chart",
        incidents,
        "severity",
        [
            { key: "HIGH", label: "High", color: "high" },
            { key: "MEDIUM", label: "Medium", color: "medium" },
            { key: "LOW", label: "Low", color: "low" }
        ]
    );

    renderIncidentChart(
        "incident-type-chart",
        incidents,
        "error_code",
        [
            { key: "timeout", label: "Timeout", color: "blue" },
            { key: "auth", label: "Authentication", color: "blue" },
            { key: "rate_limit", label: "Rate Limit", color: "blue" },
            { key: "offline", label: "Offline", color: "blue" },
            { key: "schema_error", label: "Schema Error", color: "blue" },
            { key: "db_error", label: "Database Error", color: "blue" }
        ]
    );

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

        const failedElement = document.getElementById("failed-requests");

        failedElement.className = metrics.failed_requests > 0
            ? "card-value text-danger"
            : "card-value";

        renderIncidents(data.incidents);
        renderIncidentAnalytics(data.incidents);

        document.getElementById("incident-detail").className = "empty-state";
        setText("incident-detail", "장애 기록을 선택해 주세요.");

        document.getElementById("response-history").className = "empty-state";
        setText("response-history", "장애 대응 및 복구 기록이 표시됩니다.");

    } catch (error) {

        setText("total-incidents", "--");
        setText("open-incidents", "--");
        setText("resolved-incidents", "--");
        setText("failed-requests", "--");
        document.getElementById("open-incidents").className =
            "card-value text-muted";

        document.getElementById("failed-requests").className =
            "card-value text-muted";
        setText("incident-count", "--");

        showTableMessage("장애 기록 조회에 실패했습니다.");
        setText("severity-chart", "장애 분석 데이터 조회 실패");
        setText("incident-type-chart", "장애 분석 데이터 조회 실패");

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
            const timelineStates = {
                SUCCESS: "timeline-success",
                FAILURE: "timeline-failure",
                PENDING: "timeline-pending",
                SKIPPED: "timeline-skipped"
            };

            item.className =
                `timeline-item ${timelineStates[action.action_result] || "timeline-skipped"}`;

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
            time.textContent =
                `Recorded: ${formatKST(action.executed_at)}`;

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
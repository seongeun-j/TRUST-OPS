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


async function loadOverview() {

    try {

        const [current, metrics] = await Promise.all([
            getJSON("/api/live/current"),
            getJSON("/api/monitor/metrics")
        ]);

        const latest = current.latest;
        const status = current.status;

        setText(
            "kev-count",
            latest
                ? `${latest.normalized_value.toLocaleString("ko-KR")} ${latest.unit}`
                : "--"
        );

        const trust = status?.trust_status ?? "UNAVAILABLE";

        setText("trust-status", trust);

        const colors = {
            TRUSTED: "text-success",
            RECOVERED: "text-success",
            DEGRADED: "text-warning",
            INVALID: "text-danger",
            UNAVAILABLE: "text-muted"
        };

        document.getElementById("trust-status").className =
            `card-value ${colors[trust] || "text-muted"}`;

        setText(
            "freshness-status",
            status
                ? `${status.freshness ?? "--"} / ${status.error_code ?? "--"}`
                : "수집된 데이터 없음"
        );

        setText(
            "success-rate",
            metrics.success_rate != null
                ? `${metrics.success_rate}%`
                : "--"
        );

        setText(
            "response-time",
            metrics.average_response_ms != null
                ? `${metrics.average_response_ms} ms`
                : "--"
        );

    } catch (error) {

        setText("kev-count", "--");
        setText("trust-status", "UNKNOWN");
        setText("success-rate", "--");
        setText("response-time", "--");

        document.getElementById("trust-status").className =
            "card-value text-warning";

        setText("freshness-status", "현재 상태 확인 실패");
        setText("refresh-message", "운영 데이터 조회에 실패했습니다.");

    }
}


const refreshButton = document.getElementById("refresh-data");

refreshButton.addEventListener("click", async () => {

    refreshButton.disabled = true;
    refreshButton.textContent = "Collecting...";

    setText("refresh-message", "외부 API 데이터를 수집하고 있습니다.");

    try {

        const response = await fetch("/api/live/refresh", {
            method: "POST"
        });

        const result = await response.json();

        if (response.status === 429) {

            setText(
                "refresh-message",
                `${result.retry_after}초 후 다시 시도해 주세요.`
            );

        } else if (result.success) {

            setText(
                "refresh-message",
                "데이터 수집 및 저장이 완료되었습니다."
            );

        } else {

            setText(
                "refresh-message",
                `수집 실패: ${result.error_code || result.message || "UNKNOWN"}`
            );

        }

        await Promise.all([
            loadOverview(),
            loadDataDetails(),
            loadSystemHealth(),
            loadOperationalEvents()
        ]);

        if (result.error_code === "db_error") {

            setText("trust-status", "UNKNOWN");
            setText("freshness-status", "DB 저장 장애 발생");

            document.getElementById("trust-status").className =
                "card-value text-danger";

            setBadge("health-db", "WRITE FAILED", "text-danger");
            setBadge("health-api", "UNKNOWN", "text-muted");

        }

    } catch (error) {

        setText("refresh-message", "서버 요청에 실패했습니다.");

    } finally {

        refreshButton.disabled = false;
        refreshButton.textContent = "Refresh Data";

    }

});


loadOverview();

// =========================
// DATA SOURCE
// =========================

function formatKST(value) {

    if (!value) return "제공되지 않음";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "확인 불가";
    }

    return new Intl.DateTimeFormat("ko-KR", {
        timeZone: "Asia/Seoul",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    }).format(date) + " KST";
}


function renderSource(latest) {

    setText("source-name", latest?.source_name);
    setText("source-time", formatKST(latest?.source_time));
    setText("fetched-at", formatKST(latest?.fetched_at));
    setText("record-date", latest?.record_date);
    setText("record-timezone", latest?.record_timezone);

    const link = document.getElementById("source-url");

    link.removeAttribute("href");
    link.textContent = latest?.source_url ?? "--";

    if (latest?.source_url) {

        try {

            const url = new URL(latest.source_url);

            if (url.protocol === "https:") {
                link.href = url.href;
            }

        } catch (error) {}

    }
}


// =========================
// DATA COMPARISON
// =========================

function renderDelta(comparison) {

    const element = document.getElementById("data-delta");

    element.className = "badge text-muted";

    if (
        comparison?.comparison_status !== "comparable"
        || comparison.delta == null
    ) {
        element.textContent = "비교 데이터 부족";
        return;
    }

    const delta = comparison.delta;
    const prefix = delta > 0 ? "+" : "";

    element.textContent =
        `${prefix}${delta.toLocaleString("ko-KR")} ${comparison.unit ?? ""}`;

    if (delta > 0) {
        element.className = "badge text-warning";
    } else if (delta < 0) {
        element.className = "badge text-success";
    }

}


// =========================
// TREND CHART
// =========================

function renderTrend(readings) {

    const container = document.getElementById("trend-chart");

    container.replaceChildren();

    const records = readings
        .filter(row => Number.isFinite(row.normalized_value))
        .sort((a, b) => a.record_date.localeCompare(b.record_date))
        .slice(-14);

    if (records.length === 0) {

        container.textContent = "저장된 데이터가 없습니다.";

        setText("trend-description", "수집 후 그래프가 표시됩니다.");

        return;
    }

    setText(
        "trend-description",
        records.length === 1
            ? "저장 기록 1일 · 다음 날짜부터 변화량 비교 가능"
            : `최근 ${records.length}개 날짜의 저장 기록`
    );

    const ns = "http://www.w3.org/2000/svg";

    const width = 720;
    const height = 240;

    const left = 65;
    const right = 25;
    const top = 25;
    const bottom = 40;

    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;

    const values = records.map(row => row.normalized_value);

    const minimum = Math.min(...values);
    const maximum = Math.max(...values);

    const padding = Math.max(1, (maximum - minimum) * 0.15);

    const min = minimum - padding;
    const max = maximum + padding;

    const svg = document.createElementNS(ns, "svg");

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "날짜별 취약점 수 변화 그래프");

    function addElement(tag, attributes, text) {

        const element = document.createElementNS(ns, tag);

        for (const [key, value] of Object.entries(attributes)) {
            element.setAttribute(key, value);
        }

        if (text !== undefined) {
            element.textContent = text;
        }

        svg.appendChild(element);

        return element;
    }

    // 가로 기준선 및 Y축
    for (let i = 0; i <= 4; i++) {

        const y = top + plotHeight * i / 4;
        const value = max - (max - min) * i / 4;

        addElement("line", {
            x1: left,
            y1: y,
            x2: width - right,
            y2: y,
            stroke: "var(--border)"
        });

        addElement("text", {
            x: left - 10,
            y: y + 4,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": "end"
        }, Number(value.toFixed(1)).toLocaleString("ko-KR"));

    }

    const points = records.map((row, index) => {

        const x = records.length === 1
            ? left + plotWidth / 2
            : left + plotWidth * index / (records.length - 1);

        const y = top + plotHeight *
            (max - row.normalized_value) / (max - min);

        return { x, y, row };

    });

    // 실제 기록이 2개 이상일 때만 연결선 표시
    if (points.length > 1) {

        addElement("polyline", {
            points: points.map(p => `${p.x},${p.y}`).join(" "),
            fill: "none",
            stroke: "var(--primary)",
            "stroke-width": 2.5,
            "stroke-linejoin": "round"
        });

    }

    points.forEach(({ x, y, row }, index) => {

        const circle = addElement("circle", {
            cx: x,
            cy: y,
            r: 4.5,
            fill: "var(--primary)"
        });

        const title = document.createElementNS(ns, "title");

        title.textContent =
            `${row.record_date}: ${row.normalized_value} ${row.unit}`;

        circle.appendChild(title);

        if (
            points.length <= 7 ||
            index % 2 === 0 ||
            index === points.length - 1
        ) {

            addElement("text", {
                x,
                y: height - 12,
                fill: "var(--muted)",
                "font-size": 11,
                "text-anchor": "middle"
            }, row.record_date.slice(5));

        }

        if (points.length === 1 || index === points.length - 1) {

            addElement("text", {
                x,
                y: y - 13,
                fill: "var(--primary)",
                "font-size": 13,
                "font-weight": 700,
                "text-anchor": index === points.length - 1
                    && points.length > 1 ? "end" : "middle"
            }, row.normalized_value.toLocaleString("ko-KR"));

        }

    });

    container.appendChild(svg);

}


async function loadDataDetails() {

    try {

        const [current, history] = await Promise.all([
            getJSON("/api/live/current"),
            getJSON("/api/live/history")
        ]);

        renderSource(current.latest);
        renderDelta(current.comparison);
        renderTrend(history.readings);

    } catch (error) {

        renderSource(null);
        renderDelta(null);

        setText("trend-chart", "데이터 이력 조회 실패");
        setText("trend-description", "현재 기록을 확인할 수 없습니다.");

    }

}


loadDataDetails();

// =========================
// SYSTEM HEALTH
// =========================

function setBadge(id, value, color) {

    const element = document.getElementById(id);

    element.textContent = value;
    element.className = `badge ${color}`;

}


async function checkHealth(url) {

    try {

        const response = await fetch(url, {
            cache: "no-store"
        });

        return response.ok ? "UP" : "DOWN";

    } catch (error) {

        return "UNKNOWN";

    }

}


async function loadSystemHealth() {

    const [appHealth, dbHealth] = await Promise.all([
        checkHealth("/health/live"),
        checkHealth("/health/ready")
    ]);

    const healthColors = {
        UP: "text-success",
        DOWN: "text-danger",
        UNKNOWN: "text-muted"
    };

    setBadge(
        "health-app",
        appHealth,
        healthColors[appHealth]
    );

    setBadge(
        "health-db",
        dbHealth,
        healthColors[dbHealth]
    );

    try {

        const [current, metrics] = await Promise.all([
            getJSON("/api/live/current"),
            getJSON("/api/monitor/metrics")
        ]);

        const status = current.status;

        if (!status || !status.freshness) {

            setBadge(
                "health-api",
                "UNKNOWN",
                "text-muted"
            );

        } else if (status.freshness === "fresh") {

            setBadge(
                "health-api",
                "SUCCESS",
                "text-success"
            );

        } else {

            setBadge(
                "health-api",
                "FAILED",
                "text-danger"
            );

        }

        setBadge(
            "health-incidents",
            `${metrics.open_incidents} OPEN`,
            metrics.open_incidents > 0
                ? "text-danger"
                : "text-success"
        );

    } catch (error) {

        setBadge("health-api", "UNKNOWN", "text-muted");
        setBadge("health-incidents", "UNKNOWN", "text-muted");

    }

    setText(
        "health-checked-at",
        `Last checked: ${formatKST(new Date().toISOString())}`
    );

}


// =========================
// OPERATIONAL EVENTS
// =========================

function createCell(value, className = "") {

    const cell = document.createElement("td");

    cell.textContent = value ?? "--";
    cell.className = className;

    return cell;

}


function showEventMessage(message) {

    const tbody = document.getElementById("event-table-body");

    tbody.replaceChildren();

    const row = document.createElement("tr");
    const cell = createCell(message, "text-muted");

    cell.colSpan = 6;

    row.appendChild(cell);
    tbody.appendChild(row);

}


async function loadOperationalEvents() {

    try {

        const data = await getJSON("/api/monitor/events");

        const events = data.events.slice(0, 10);

        const tbody = document.getElementById("event-table-body");

        tbody.replaceChildren();

        setText(
            "event-count",
            `${events.length} / ${data.count} Events`
        );

        if (events.length === 0) {

            showEventMessage("저장된 운영 기록이 없습니다.");
            return;

        }

        events.forEach(event => {

            const row = document.createElement("tr");

            const resultColor =
                event.result === "SUCCESS"
                    ? "text-success"
                    : "text-danger";

            row.appendChild(
                createCell(formatKST(event.completed_at))
            );

            row.appendChild(
                createCell(event.signal_id)
            );

            row.appendChild(
                createCell(event.result, resultColor)
            );

            row.appendChild(
                createCell(event.http_status)
            );

            row.appendChild(
                createCell(
                    event.response_ms != null
                        ? `${event.response_ms} ms`
                        : "--"
                )
            );

            row.appendChild(
                createCell(
                    event.error_code,
                    event.error_code === "none"
                        ? "text-muted"
                        : "text-danger"
                )
            );

            tbody.appendChild(row);

        });

    } catch (error) {

        setText("event-count", "--");
        showEventMessage("운영 기록 조회에 실패했습니다.");

    }

}


loadSystemHealth();
loadOperationalEvents();
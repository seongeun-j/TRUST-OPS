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
            loadOperationalEvents(),
            loadPerformanceCharts()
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
        .filter(row =>
            Number.isFinite(row.normalized_value) &&
            Number.isFinite(Date.parse(row.record_date))
        )
        .sort((a, b) =>
            a.record_date.localeCompare(b.record_date)
        )
        .slice(-14);

    if (records.length === 0) {
        container.textContent = "저장된 데이터가 없습니다.";

        setText(
            "trend-description",
            "수집 후 그래프가 표시됩니다."
        );

        return;
    }

    setText(
        "trend-description",
        records.length === 1
            ? "저장 기록 1일 · 비교 데이터 수집 대기 중"
            : `최근 ${records.length}개 수집 날짜 · KST 기준`
    );

    const ns = "http://www.w3.org/2000/svg";

    const width = 720;
    const height = 260;

    const left = 65;
    const right = 42;
    const top = 35;
    const bottom = 40;

    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;

    const values = records.map(
        row => row.normalized_value
    );

    const minimum = Math.min(...values);
    const maximum = Math.max(...values);

    // 정수 단위 Y축 계산
    const rawStep = Math.max(
        1,
        (maximum - minimum) / 4
    );

    const magnitude =
        Math.pow(10, Math.floor(Math.log10(rawStep)));

    const step =
        ([1, 2, 5, 10].find(
            n => n * magnitude >= rawStep
        ) || 10) * magnitude;

    const min = Math.max(
        0,
        Math.floor((minimum - step) / step) * step
    );

    const max =
        Math.ceil((maximum + step) / step) * step;

    const svg = document.createElementNS(ns, "svg");

    svg.setAttribute(
        "viewBox",
        `0 0 ${width} ${height}`
    );

    svg.setAttribute("role", "img");

    svg.setAttribute(
        "aria-label",
        "실제 수집 날짜별 CISA KEV 취약점 수"
    );

    svg.classList.add("trend-svg");

    function addElement(
        tag,
        attributes = {},
        text,
        parent = svg
    ) {
        const element =
            document.createElementNS(ns, tag);

        for (const [key, value] of Object.entries(attributes)) {
            element.setAttribute(key, value);
        }

        if (text !== undefined) {
            element.textContent = text;
        }

        parent.appendChild(element);

        return element;
    }

    function getY(value) {
        return top + plotHeight *
            (max - value) / (max - min);
    }

    // 영역 그래프 그라데이션
    const defs = addElement("defs");

    const gradient = addElement(
        "linearGradient",
        {
            id: "trend-area-gradient",
            x1: "0%",
            y1: "0%",
            x2: "0%",
            y2: "100%"
        },
        undefined,
        defs
    );

    addElement(
        "stop",
        {
            offset: "0%",
            "stop-color": "var(--chart-primary)",
            "stop-opacity": "0.24"
        },
        undefined,
        gradient
    );

    addElement(
        "stop",
        {
            offset: "100%",
            "stop-color": "var(--chart-primary)",
            "stop-opacity": "0.02"
        },
        undefined,
        gradient
    );

    // 정수 Y축 및 가로 기준선
    for (let value = min; value <= max; value += step) {
        const y = getY(value);

        addElement("line", {
            x1: left,
            y1: y,
            x2: width - right,
            y2: y,
            stroke: "var(--chart-grid)",
            "stroke-dasharray": "4 4"
        });

        addElement("text", {
            x: left - 12,
            y: y + 4,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": "end"
        }, value.toLocaleString("ko-KR"));
    }

    // 실제 날짜 간격을 기준으로 X축 위치 계산
    const firstTime = Date.parse(
        records[0].record_date
    );

    const lastTime = Date.parse(
        records[records.length - 1].record_date
    );

    const points = records.map(row => {
        const time = Date.parse(row.record_date);

        const x = firstTime === lastTime
            ? left + plotWidth / 2
            : left + plotWidth *
                (time - firstTime) /
                (lastTime - firstTime);

        return {
            x,
            y: getY(row.normalized_value),
            row
        };
    });

    // 실제 데이터가 2건 이상일 때만 영역과 연결선 표시
    if (points.length > 1) {
        const first = points[0];
        const last = points[points.length - 1];

        const linePath = points
            .map((point, index) =>
                `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`
            )
            .join(" ");

        const baseline = top + plotHeight;

        const areaPath = `
            ${linePath}
            L ${last.x} ${baseline}
            L ${first.x} ${baseline}
            Z
        `;

        addElement("path", {
            d: areaPath,
            fill: "url(#trend-area-gradient)"
        });

        addElement("path", {
            d: linePath,
            fill: "none",
            stroke: "var(--chart-primary)",
            "stroke-width": 3,
            "stroke-linecap": "round",
            "stroke-linejoin": "round"
        });
    }

    // 데이터 포인트
    points.forEach(({ x, y, row }, index) => {
        const group = addElement("g", {
            class: "trend-point",
            tabindex: "0",
            "aria-label":
                `${row.record_date}: ${row.normalized_value} ${row.unit}`
        });

        addElement(
            "title",
            {},
            `${row.record_date} · ${
                row.normalized_value.toLocaleString("ko-KR")
            } ${row.unit}`,
            group
        );

        addElement("circle", {
            cx: x,
            cy: y,
            r: 10,
            fill: "var(--chart-primary)",
            opacity: 0.12,
            class: "trend-point-halo"
        }, undefined, group);

        addElement("circle", {
            cx: x,
            cy: y,
            r: 5,
            fill: "var(--card)",
            stroke: "var(--chart-primary)",
            "stroke-width": 2.5
        }, undefined, group);

        // 데이터가 적으면 모든 수치 표시
        if (
            points.length <= 5 ||
            index === points.length - 1
        ) {
            addElement("text", {
                x,
                y: y - 16,
                fill: "var(--chart-primary)",
                "font-size": 13,
                "font-weight": 700,
                "text-anchor": "middle"
            }, row.normalized_value.toLocaleString("ko-KR"));
        }

        // 데이터가 많을 때 날짜 라벨 겹침 방지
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

function createEventResultCell(result) {
    const cell = document.createElement("td");
    const badge = document.createElement("span");

    badge.className = "event-result-badge";

    if (result === "SUCCESS") {
        badge.classList.add("event-success");

    } else if (result === "FAILURE") {
        badge.classList.add("event-failure");

    } else {
        badge.classList.add("event-unknown");
    }

    badge.textContent = result ?? "--";

    cell.appendChild(badge);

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


            row.appendChild(
                createCell(formatKST(event.completed_at))
            );

            row.appendChild(
                createCell(event.signal_id)
            );

            row.appendChild(
                createEventResultCell(event.result)
            );

            row.appendChild(
                createCell(
                    event.http_status,
                    "event-http-code"
                )
            );
            row.appendChild(
                createCell(
                    Number.isFinite(event.response_ms)
                        ? `${event.response_ms.toFixed(2)} ms`
                        : "--",
                    "event-latency"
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

/* =========================
   REQUEST PERFORMANCE
========================= */

function renderRequestDonut(metrics) {
    const success = metrics.successful_requests;
    const failed = metrics.failed_requests;
    const total = metrics.total_requests;

    const donut = document.getElementById("request-donut");

    setText("chart-success-count", success);
    setText("chart-failure-count", failed);
    setText("chart-total-count", total);

    if (total <= 0) {
        setText("donut-rate", "--");

        donut.style.background = "var(--border)";

        donut.setAttribute(
            "aria-label",
            "저장된 요청 기록 없음"
        );

        return;
    }

    const rate = success / total * 100;
    const angle = success / total * 360;

    setText(
        "donut-rate",
        `${Number(rate.toFixed(1))}%`
    );

    donut.style.background = `
        conic-gradient(
            var(--chart-primary) 0deg ${angle}deg,
            var(--danger) ${angle}deg 360deg
        )
    `;

    donut.setAttribute("role", "img");

    donut.setAttribute(
        "aria-label",
        `전체 ${total}건, 성공 ${success}건, 실패 ${failed}건`
    );
}


function renderLatencyChart(events) {
    const container =
        document.getElementById("latency-chart");

    container.replaceChildren();

    const records = events
        .filter(row =>
            Number.isFinite(row.response_ms) &&
            row.response_ms >= 0
        )
        .sort((a, b) =>
            b.request_id - a.request_id
        )
        .slice(0, 10)
        .reverse();

    if (records.length === 0) {
        container.textContent = "저장된 요청 기록이 없습니다.";

        setText("latency-min", "--");
        setText("latency-average", "--");
        setText("latency-max", "--");

        return;
    }

    const values = records.map(
        row => row.response_ms
    );

    const minimum = Math.min(...values);
    const maximum = Math.max(...values);

    const average =
        values.reduce((sum, value) => sum + value, 0)
        / values.length;

    setText(
        "latency-min",
        `${minimum.toFixed(2)} ms`
    );

    setText(
        "latency-average",
        `${average.toFixed(2)} ms`
    );

    setText(
        "latency-max",
        `${maximum.toFixed(2)} ms`
    );

    const ns = "http://www.w3.org/2000/svg";

    const width = 640;
    const height = 220;

    const left = 48;
    const right = 20;
    const top = 24;
    const bottom = 32;

    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;

    const axisStep = Math.max(
        1,
        Math.ceil(maximum / 400) * 100
    );

    const axisMax = axisStep * 4;

    const svg = document.createElementNS(ns, "svg");

    svg.setAttribute(
        "viewBox",
        `0 0 ${width} ${height}`
    );

    svg.setAttribute("role", "img");

    svg.setAttribute(
        "aria-label",
        "최근 API 요청별 실제 응답 시간"
    );

    function addElement(
        tag,
        attributes,
        text,
        parent = svg
    ) {
        const element =
            document.createElementNS(ns, tag);

        for (const [key, value] of Object.entries(attributes)) {
            element.setAttribute(key, value);
        }

        if (text !== undefined) {
            element.textContent = text;
        }

        parent.appendChild(element);

        return element;
    }

    for (let i = 0; i <= 4; i++) {
        const y = top + plotHeight * i / 4;

        const value = axisMax - axisStep * i;

        addElement("line", {
            x1: left,
            y1: y,
            x2: width - right,
            y2: y,
            stroke: "var(--chart-grid)",
            "stroke-dasharray": "4 4"
        });

        addElement("text", {
            x: left - 10,
            y: y + 4,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": "end"
        }, value.toLocaleString("ko-KR"));
    }

    const slotWidth = plotWidth / records.length;

    const barWidth = Math.min(
        42,
        slotWidth * 0.58
    );

    records.forEach((row, index) => {
        const barHeight =
            row.response_ms / axisMax * plotHeight;

        const x =
            left + slotWidth * index
            + (slotWidth - barWidth) / 2;

        const y =
            top + plotHeight - barHeight;

        const color = row.result === "SUCCESS"
            ? "var(--chart-primary)"
            : "var(--danger)";

        const bar = addElement("rect", {
            x,
            y,
            width: barWidth,
            height: barHeight,
            rx: Math.min(7, barHeight / 2),
            fill: color,
            class: "latency-bar",
            tabindex: "0",
            "aria-label":
                `요청 ${row.request_id}, ${row.response_ms} ms`
        });

        addElement(
            "title",
            {},
            `Request #${row.request_id} · ${row.response_ms} ms · ${row.result}`,
            bar
        );

        if (records.length <= 6) {
            addElement("text", {
                x: x + barWidth / 2,
                y: y - 9,
                fill: "var(--text)",
                "font-size": 11,
                "font-weight": 600,
                "text-anchor": "middle"
            }, row.response_ms.toFixed(1));
        }

        addElement("text", {
            x: x + barWidth / 2,
            y: height - 10,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": "middle"
        }, `#${row.request_id}`);
    });

    container.appendChild(svg);
}


async function loadPerformanceCharts() {
    try {
        const [metrics, eventData] = await Promise.all([
            getJSON("/api/monitor/metrics"),
            getJSON("/api/monitor/events")
        ]);

        renderRequestDonut(metrics);
        renderLatencyChart(eventData.events);

    } catch (error) {
        console.error("Performance charts:", error);

        document.getElementById(
            "latency-chart"
        ).textContent = "운영 기록을 불러오지 못했습니다.";

        document.getElementById(
            "request-donut"
        ).style.background = "var(--border)";

        [
            "donut-rate",
            "chart-success-count",
            "chart-failure-count",
            "chart-total-count",
            "latency-min",
            "latency-average",
            "latency-max"
        ].forEach(id => setText(id, "--"));
    }
}

loadPerformanceCharts();
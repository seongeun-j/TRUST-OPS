// ========================================
// TRUST OPS - SIMULATION LAB
// ========================================

let executionHistory = [];
let isRunning = false;
let latestJSON = "";

// ========================================
// COMMON
// ========================================

async function postJSON(url, body = {}) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(body)
    });

    const data = await response.json();

    if (!response.ok) {
        throw new Error(
            data.message || `HTTP ${response.status}`
        );
    }

    return data;
}

function setText(id, value) {
    document.getElementById(id).textContent =
        value ?? "--";
}

function setStatus(id, value, color, baseClass = "") {
    const element = document.getElementById(id);

    element.textContent = value ?? "--";
    element.className = `${baseClass} ${color}`.trim();
}

function setMessage(message, color = "text-muted") {
    setStatus(
        "lab-message",
        message,
        color,
        "card-description"
    );
}

function setBusy(busy) {
    isRunning = busy;

    document.querySelectorAll(
        ".scenario-button, #retry-lab, #reset-lab"
    ).forEach(button => {
        button.disabled = busy;
    });

    document.querySelector(".lab-control")
        .setAttribute("aria-busy", String(busy));
}

function formatValue(value, unit = "pt") {
    if (value == null) return "--";

    return `${Number(value).toLocaleString("ko-KR")} ${unit}`;
}

function getKSTTime() {
    return new Intl.DateTimeFormat("ko-KR", {
        timeZone: "Asia/Seoul",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    }).format(new Date());
}

// ========================================
// RESULT SUMMARY
// ========================================

function renderResultSummary(data, scenario) {
    const panel = document.getElementById(
        "lab-result-summary"
    );

    if (scenario === "RESET") {
        panel.dataset.state = "idle";

        setText("lab-result-symbol", "◇");
        setText("lab-result-heading", "Ready to simulate");
        setText(
            "lab-result-description",
            "LAB 초기화 완료. 새로운 실험을 시작하세요."
        );

        return;
    }

    if (data.success) {
        const recovered =
            data.trust_status === "RECOVERED";

        panel.dataset.state = "success";

        setText("lab-result-symbol", "✓");

        setText(
            "lab-result-heading",
            recovered
                ? "Recovery Completed"
                : "Collection Successful"
        );

        setText(
            "lab-result-description",
            recovered
                ? "정상 데이터 복구가 완료되었습니다."
                : "정상 데이터 수집 및 저장이 완료되었습니다."
        );

    } else {
        panel.dataset.state = "failure";

        setText("lab-result-symbol", "!");
        setText("lab-result-heading", "Simulated Failure");

        setText(
            "lab-result-description",
            data.stored_value != null
                ? `합성 장애 처리 완료 · 현재 저장값 ${formatValue(
                    data.stored_value,
                    data.latest?.unit || "pt"
                )}`
                : "합성 장애 처리 완료 · 저장된 정상 데이터 없음"
        );
    }
}

// ========================================
// JSON VIEWER
// ========================================

function renderJSON(data) {
    const viewer = document.getElementById("lab-json");

    latestJSON = data
        ? JSON.stringify(data, null, 2)
        : "";

    viewer.replaceChildren();

    if (!latestJSON) {
        viewer.textContent = "저장된 데이터가 없습니다.";
        return;
    }

    const pattern =
        /("(?:\\.|[^"\\])*"\s*:)|("(?:\\.|[^"\\])*")|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|\b(true|false|null)\b/g;

    let previousIndex = 0;

    for (const match of latestJSON.matchAll(pattern)) {
        viewer.append(
            document.createTextNode(
                latestJSON.slice(previousIndex, match.index)
            )
        );

        const token = document.createElement("span");

        token.className = match[1]
            ? "lab-json-key"
            : match[2]
                ? "lab-json-string"
                : match[3]
                    ? "lab-json-number"
                    : "lab-json-literal";

        token.textContent = match[0];

        viewer.append(token);

        previousIndex = match.index + match[0].length;
    }

    viewer.append(
        document.createTextNode(
            latestJSON.slice(previousIndex)
        )
    );
}

// ========================================
// RENDER RESULT
// ========================================

function renderResult(data, scenario) {
    const freshnessColors = {
        fresh: "text-success",
        stale: "text-warning"
    };

    const trustColors = {
        TRUSTED: "text-success",
        DEGRADED: "text-warning",
        INVALID: "text-danger",
        UNAVAILABLE: "text-muted",
        RECOVERED: "text-success"
    };

    setStatus(
        "lab-freshness",
        data.freshness?.toUpperCase(),
        freshnessColors[data.freshness] || "text-muted",
        "card-value"
    );

    setStatus(
        "lab-trust",
        data.trust_status,
        trustColors[data.trust_status] || "text-muted",
        "card-value"
    );

    setText(
        "lab-value",
        formatValue(
            data.stored_value,
            data.latest?.unit || "pt"
        )
    );

    setText("lab-count", data.row_count);
    setText("lab-scenario", scenario);
    setText("lab-date", data.record_date);

    setStatus(
        "lab-error",
        data.error_code,
        data.error_code === "none"
            ? "text-success"
            : data.error_code
                ? "text-danger"
                : "text-muted"
    );

    const delta = data.delta;

    setText(
        "lab-delta",
        delta == null
            ? "--"
            : `${delta > 0 ? "+" : ""}${delta} ${data.latest?.unit || "pt"}`
    );

    setStatus(
        "lab-result",
        scenario === "RESET"
            ? "--"
            : data.success ? "SUCCESS" : "FAILURE",
        scenario === "RESET"
            ? "text-muted"
            : data.success ? "text-success" : "text-danger"
    );

    renderResultSummary(data, scenario);
    renderJSON(data.latest);
}

// ========================================
// EXECUTION HISTORY
// ========================================

function createCell(value, color = "") {
    const cell = document.createElement("td");

    cell.textContent = value ?? "--";
    cell.className = color;

    return cell;
}

function addHistory(data, scenario) {
    executionHistory.unshift({
        time: getKSTTime(),
        scenario,
        freshness: data.freshness,
        errorCode: data.error_code,
        storedValue: formatValue(
            data.stored_value,
            data.latest?.unit || "pt"
        ),
        numericValue: data.stored_value,
        unit: data.latest?.unit || "pt",
        rowCount: data.row_count,
        success: data.success
    });

    renderHistory();
    renderTrend();
}

function renderHistory() {
    const tbody = document.getElementById("lab-event-body");

    tbody.replaceChildren();

    setText(
        "lab-event-count",
        `${executionHistory.length} Events`
    );

    if (executionHistory.length === 0) {
        const row = document.createElement("tr");

        const cell = createCell(
            "실행된 시나리오가 없습니다.",
            "text-muted lab-empty-cell"
        );

        cell.colSpan = 7;

        row.appendChild(cell);
        tbody.appendChild(row);

        return;
    }

    executionHistory.forEach(event => {
        const row = document.createElement("tr");

        row.appendChild(createCell(event.time));
        row.appendChild(createCell(event.scenario));

        row.appendChild(createCell(
            event.freshness?.toUpperCase(),
            event.freshness === "fresh"
                ? "text-success"
                : "text-warning"
        ));

        row.appendChild(createCell(event.errorCode));

        row.appendChild(createCell(
            event.storedValue,
            "lab-history-value"
        ));

        row.appendChild(createCell(event.rowCount));

        const resultCell = document.createElement("td");
        const badge = document.createElement("span");

        badge.className = event.success
            ? "lab-status-pill lab-status-success"
            : "lab-status-pill lab-status-failure";

        badge.textContent = event.success
            ? "SUCCESS"
            : "FAILURE";

        resultCell.appendChild(badge);
        row.appendChild(resultCell);

        tbody.appendChild(row);
    });
}

// ========================================
// SIMULATION TREND
// ========================================

function renderTrend() {
    const container = document.getElementById("lab-trend");

    container.replaceChildren();

    const events = [...executionHistory]
        .reverse()
        .slice(-12);

    const values = events
        .map(event => event.numericValue)
        .filter(value => Number.isFinite(value));

    if (!values.length) {
        const empty = document.createElement("div");

        empty.className = "lab-chart-empty";
        empty.textContent =
            "표시할 저장값이 없습니다. 정상 시나리오를 실행하세요.";

        container.appendChild(empty);
        return;
    }

    const ns = "http://www.w3.org/2000/svg";

    const width = Math.max(600, events.length * 100);
    const height = 260;

    const left = 55;
    const right = 35;
    const top = 35;
    const bottom = 65;

    const min = Math.floor(Math.min(...values) / 5) * 5 - 5;
    const max = Math.ceil(Math.max(...values) / 5) * 5 + 5;

    const svg = document.createElementNS(ns, "svg");

    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "실행 단계별 LAB 저장값 변화");

    function element(tag, attrs, content) {
        const node = document.createElementNS(ns, tag);

        Object.entries(attrs).forEach(([key, value]) => {
            node.setAttribute(key, value);
        });

        if (content != null) {
            node.textContent = content;
        }

        svg.appendChild(node);

        return node;
    }

    const x = index =>
        events.length === 1
            ? (width + left - right) / 2
            : left + index *
                (width - left - right) / (events.length - 1);

    const y = value =>
        height - bottom -
        (value - min) / (max - min) *
        (height - top - bottom);

    const tickStep = Math.max(
        1,
        Math.ceil((max - min) / 4)
    );

    for (let value = min; value <= max; value += tickStep) {
        element("line", {
            x1: left,
            y1: y(value),
            x2: width - right,
            y2: y(value),
            class: "lab-chart-gridline"
        });

        element("text", {
            x: left - 10,
            y: y(value) + 4,
            "text-anchor": "end",
            class: "lab-chart-axis"
        }, value);
    }

    let previousPoint = null;

    events.forEach((event, index) => {
        const currentX = x(index);

        element("text", {
            x: currentX,
            y: height - 38,
            "text-anchor": "middle",
            class: "lab-chart-axis"
        }, event.scenario.startsWith("RETRY")
            ? "RETRY"
            : event.scenario);

        element("text", {
            x: currentX,
            y: height - 20,
            "text-anchor": "middle",
            class: "lab-chart-axis"
        }, `#${executionHistory.length - events.length + index + 1}`);

        if (!Number.isFinite(event.numericValue)) {
            previousPoint = null;
            return;
        }

        const currentY = y(event.numericValue);

        if (previousPoint) {
            element("line", {
                x1: previousPoint.x,
                y1: previousPoint.y,
                x2: currentX,
                y2: currentY,
                class: "lab-chart-line"
            });
        }

        previousPoint = {
            x: currentX,
            y: currentY
        };
    });

    events.forEach((event, index) => {
        if (!Number.isFinite(event.numericValue)) return;

        const point = element("circle", {
            cx: x(index),
            cy: y(event.numericValue),
            r: 6,
            class: event.success
                ? "lab-chart-point-success"
                : "lab-chart-point-failure"
        });

        const tooltip = document.createElementNS(ns, "title");

        tooltip.textContent =
            `${event.scenario}: ${event.storedValue} / ${event.errorCode}`;

        point.appendChild(tooltip);

        element("text", {
            x: x(index),
            y: y(event.numericValue) - 14,
            "text-anchor": "middle",
            class: "lab-chart-value"
        }, event.numericValue);
    });

    container.appendChild(svg);
}

// ========================================
// RUN SCENARIO
// ========================================

async function runScenario(fixtureName) {
    if (isRunning) return;

    setBusy(true);
    setMessage(`${fixtureName} 실행 중...`);

    try {
        const data = await postJSON(
            "/api/simulation/run",
            { fixture_name: fixtureName }
        );

        renderResult(data, fixtureName);
        addHistory(data, fixtureName);

        setMessage(
            data.success
                ? "정상 데이터 처리 완료"
                : `합성 장애 처리 완료: ${data.error_code}`,
            data.success
                ? "text-success"
                : "text-warning"
        );

    } catch (error) {
        setMessage(
            `실행 오류: ${error.message}`,
            "text-danger"
        );

    } finally {
        setBusy(false);
    }
}

// ========================================
// RESET
// ========================================

async function resetLab() {
    if (isRunning) return;

    setBusy(true);
    setMessage("LAB 초기화 중...");

    try {
        const data = await postJSON(
            "/api/simulation/reset"
        );

        executionHistory = [];

        renderResult(data, "RESET");
        renderHistory();
        renderTrend();

        setMessage(
            "LAB 초기화 완료. LIVE 데이터에는 영향을 주지 않습니다.",
            "text-success"
        );

    } catch (error) {
        setMessage(
            `초기화 오류: ${error.message}`,
            "text-danger"
        );

    } finally {
        setBusy(false);
    }
}

// ========================================
// RETRY
// ========================================

async function retryLab() {
    if (isRunning) return;

    setBusy(true);
    setMessage("장애 재시도 중...");

    try {
        const data = await postJSON(
            "/api/simulation/retry"
        );

        if (!data.executed) {
            const reason =
                data.decision?.reason ||
                "재시도할 수 없습니다.";

            const wait =
                data.decision?.wait_seconds || 0;

            setMessage(
                wait > 0
                    ? `${reason} 남은 대기 시간: ${wait}초`
                    : reason,
                "text-warning"
            );

            return;
        }

        if (!data.result) {
            throw new Error("재시도 결과가 없습니다.");
        }

        renderResult(
            data.result,
            "RETRY / RECOVER-D2"
        );

        addHistory(
            data.result,
            "RETRY / RECOVER-D2"
        );

        setMessage(
            data.result.success
                ? "재시도 성공. 정상 데이터 복구 완료."
                : "재시도 후에도 장애가 발생했습니다.",
            data.result.success
                ? "text-success"
                : "text-danger"
        );

    } catch (error) {
        setMessage(
            `재시도 오류: ${error.message}`,
            "text-danger"
        );

    } finally {
        setBusy(false);
    }
}

// ========================================
// EVENT LISTENERS
// ========================================

document.querySelectorAll(".scenario-button")
    .forEach(button => {
        button.addEventListener("click", () => {
            runScenario(button.dataset.fixture);
        });
    });

document.getElementById("reset-lab")
    .addEventListener("click", resetLab);

document.getElementById("retry-lab")
    .addEventListener("click", retryLab);

document.getElementById("lab-copy-json")
    .addEventListener("click", async event => {
        if (!latestJSON) return;

        const button = event.currentTarget;

        try {
            await navigator.clipboard.writeText(latestJSON);

            button.textContent = "Copied!";

            setTimeout(() => {
                button.textContent = "Copy";
            }, 1500);

        } catch {
            setMessage(
                "복사하지 못했습니다. JSON을 직접 선택하여 복사해 주세요.",
                "text-warning"
            );
        }
    });

document.getElementById("lab-toggle-json")
    .addEventListener("click", event => {
        const viewer = document.getElementById("lab-json");

        viewer.hidden = !viewer.hidden;

        event.currentTarget.textContent =
            viewer.hidden ? "Expand" : "Collapse";

        event.currentTarget.setAttribute(
            "aria-expanded",
            String(!viewer.hidden)
        );
    });
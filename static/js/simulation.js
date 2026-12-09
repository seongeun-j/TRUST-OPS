// =========================
// SIMULATION LAB
// =========================

let executionHistory = [];
let isRunning = false;


// =========================
// COMMON FUNCTIONS
// =========================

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


// =========================
// RENDER RESULT
// =========================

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

    if (scenario === "RESET") {

        setStatus(
            "lab-result",
            "--",
            "text-muted"
        );

    } else {

        setStatus(
            "lab-result",
            data.success ? "SUCCESS" : "FAILURE",
            data.success ? "text-success" : "text-danger"
        );

    }

    setText(
        "lab-json",
        data.latest
            ? JSON.stringify(data.latest, null, 2)
            : "저장된 데이터가 없습니다."
    );

}


// =========================
// EXECUTION HISTORY
// =========================

function createCell(value, color = "") {

    const cell = document.createElement("td");

    cell.textContent = value ?? "--";
    cell.className = color;

    return cell;

}


function addHistory(data, scenario) {

    executionHistory.unshift({
        time: getKSTTime(),
        scenario: scenario,
        freshness: data.freshness,
        errorCode: data.error_code,
        storedValue: formatValue(
            data.stored_value,
            data.latest?.unit || "pt"
        ),
        rowCount: data.row_count,
        success: data.success
    });

    renderHistory();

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
            "text-muted"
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
        row.appendChild(createCell(event.storedValue));
        row.appendChild(createCell(event.rowCount));

        row.appendChild(createCell(
            event.success ? "SUCCESS" : "FAILURE",
            event.success ? "text-success" : "text-danger"
        ));

        tbody.appendChild(row);

    });

}


// =========================
// RUN SCENARIO
// =========================

async function runScenario(fixtureName) {

    if (isRunning) return;

    setBusy(true);

    setMessage(`${fixtureName} 실행 중...`);

    try {

        const data = await postJSON(
            "/api/simulation/run",
            {
                fixture_name: fixtureName
            }
        );

        renderResult(data, fixtureName);
        addHistory(data, fixtureName);

        if (data.success) {

            setMessage(
                "정상 데이터 처리 완료",
                "text-success"
            );

        } else {

            setMessage(
                `합성 장애 처리 완료: ${data.error_code}`,
                "text-warning"
            );

        }

    } catch (error) {

        setMessage(
            `실행 오류: ${error.message}`,
            "text-danger"
        );

    } finally {

        setBusy(false);

    }

}


// =========================
// RESET LAB
// =========================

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


// =========================
// RETRY
// =========================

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

        renderResult(data.result, "RETRY / RECOVER-D2");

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


// =========================
// EVENT LISTENERS
// =========================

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
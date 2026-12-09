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

    if (!value) return "제공되지 않음";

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


function formatValue(record) {

    if (!record) return "--";

    return `${record.normalized_value.toLocaleString("ko-KR")} ${record.unit}`;

}


function createCell(value) {

    const cell = document.createElement("td");

    cell.textContent = value ?? "--";

    return cell;

}


function showTableMessage(message) {

    const tbody = document.getElementById("record-table-body");

    tbody.replaceChildren();

    const row = document.createElement("tr");
    const cell = createCell(message);

    cell.colSpan = 7;
    cell.className = "text-muted";

    row.appendChild(cell);
    tbody.appendChild(row);

}


// =========================
// RECORD DETAIL
// =========================

function showRecordDetail(record) {

    const container = document.getElementById("record-detail");

    container.replaceChildren();
    container.className = "detail-list";

    const fields = [
        ["Reading ID", record.reading_id],
        ["Signal ID", record.signal_id],
        ["Record Date", record.record_date],
        ["Value", formatValue(record)],
        ["Source Name", record.source_name],
        ["Source URL", record.source_url],
        ["Source Updated At", formatKST(record.source_time)],
        ["First Fetched At", formatKST(record.first_fetched_at)],
        ["Last Fetched At", formatKST(record.fetched_at)],
        ["Timezone", record.record_timezone]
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

    const normalized = {
        signal_id: record.signal_id,
        normalized_value: record.normalized_value,
        unit: record.unit,
        source_name: record.source_name,
        source_url: record.source_url,
        source_time: record.source_time,
        fetched_at: record.fetched_at,
        record_timezone: record.record_timezone,
        record_date: record.record_date
    };

    setText(
        "record-json",
        JSON.stringify(normalized, null, 2)
    );

}


// =========================
// RECORD TABLE
// =========================

function renderRecords(records) {

    const tbody = document.getElementById("record-table-body");

    tbody.replaceChildren();

    if (records.length === 0) {

        showTableMessage("저장된 데이터가 없습니다.");
        return;

    }

    records.forEach(record => {

        const row = document.createElement("tr");

        row.appendChild(createCell(record.reading_id));
        row.appendChild(createCell(record.record_date));
        row.appendChild(createCell(record.normalized_value));
        row.appendChild(createCell(record.unit));
        row.appendChild(createCell(record.source_name));
        row.appendChild(createCell(formatKST(record.fetched_at)));

        const actionCell = document.createElement("td");
        const button = document.createElement("button");

        button.type = "button";
        button.className = "button";
        button.textContent = "View";

        button.addEventListener("click", () => {
            showRecordDetail(record);
        });

        actionCell.appendChild(button);
        row.appendChild(actionCell);
        tbody.appendChild(row);

    });

}


// =========================
// LOAD RECORDS
// =========================

async function loadRecords() {

    const button = document.getElementById("refresh-records");

    button.disabled = true;
    button.textContent = "Loading...";

    const detail = document.getElementById("record-detail");

    detail.className = "empty-state";
    detail.textContent = "저장 기록을 선택해 주세요.";

    setText("record-json", "기록 선택 시 JSON 데이터가 표시됩니다.");

    try {

        const [history, current] = await Promise.all([
            getJSON("/api/live/history"),
            getJSON("/api/live/current")
        ]);

        const records = [...history.readings].sort(
            (a, b) => b.record_date.localeCompare(a.record_date)
        );

        const comparison = current.comparison;

        setText("total-records", records.length);
        setText("record-count", `${records.length} Records`);

        setText("latest-value", formatValue(current.latest));

        setText(
            "previous-value",
            formatValue(comparison?.previous)
        );

        const delta = document.getElementById("record-delta");

        delta.className = "card-value text-muted";

        if (
            comparison?.comparison_status === "comparable"
            && comparison.delta != null
        ) {

            const value = comparison.delta;

            delta.textContent =
                `${value > 0 ? "+" : ""}${value} ${comparison.unit}`;

            delta.className = value > 0
                ? "card-value text-warning"
                : "card-value text-primary";

            setText(
                "delta-description",
                "이전 기록 대비 변화량"
            );

        } else {

            delta.textContent = "--";

            setText(
                "delta-description",
                "비교 가능한 기록 부족"
            );

        }

        renderRecords(records);

        if (records.length > 0) {
            showRecordDetail(records[0]);
        }

    } catch (error) {

        setText("total-records", "--");
        setText("latest-value", "--");
        setText("previous-value", "--");
        setText("record-delta", "--");
        setText("record-count", "--");
        setText("delta-description", "데이터 조회 실패");

        showTableMessage("저장 기록 조회에 실패했습니다.");

        detail.className = "empty-state";
        detail.textContent = "상세 정보 조회 불가";

    } finally {

        button.disabled = false;
        button.textContent = "Refresh";

    }

}


document.getElementById("refresh-records")
    .addEventListener("click", loadRecords);

loadRecords();
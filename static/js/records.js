// =========================
// RECORD VIEW STATE
// =========================

let allRecords = [];
let selectedRecordId = null;
let latestRecordId = null;
let currentRecordJSON = "";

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
    cell.className = "records-empty-cell";

    row.appendChild(cell);
    tbody.appendChild(row);

}


// =========================
// RECORD DETAIL
// =========================

function resetRecordJSON() {

    currentRecordJSON = "";

    setText(
        "record-json",
        "기록 선택 시 JSON 데이터가 표시됩니다."
    );

    setText("selected-record-badge", "RECORD");
    setText("record-json-message", "");

    document.getElementById("copy-record-json").disabled = true;
}


function renderHighlightedJSON(value) {

    const container = document.getElementById("record-json");

    currentRecordJSON = JSON.stringify(value, null, 2);

    container.replaceChildren();

    const pattern =
        /"(?:\\.|[^"\\])*"\s*:|"(?:\\.|[^"\\])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\b(?:true|false|null)\b/g;

    let lastIndex = 0;

    for (const match of currentRecordJSON.matchAll(pattern)) {

        container.appendChild(
            document.createTextNode(
                currentRecordJSON.slice(lastIndex, match.index)
            )
        );

        const token = document.createElement("span");
        const text = match[0];

        if (text.startsWith('"')) {

            token.className = text.trimEnd().endsWith(":")
                ? "json-key"
                : "json-string";

        } else if (text === "null") {

            token.className = "json-null";

        } else if (text === "true" || text === "false") {

            token.className = "json-boolean";

        } else {

            token.className = "json-number";

        }

        token.textContent = text;

        container.appendChild(token);

        lastIndex = match.index + text.length;
    }

    container.appendChild(
        document.createTextNode(
            currentRecordJSON.slice(lastIndex)
        )
    );

    document.getElementById("copy-record-json").disabled = false;

    setText("record-json-message", "");
}


function showRecordDetail(record) {

    const container = document.getElementById("record-detail");

    container.replaceChildren();
    container.className = "record-information-grid";

    setText(
        "selected-record-badge",
        `#${record.reading_id} · ${record.record_date}`
    );

    const fields = [
        ["Reading ID", record.reading_id],
        ["Signal ID", record.signal_id],
        ["Record Date", record.record_date],
        ["Value", formatValue(record)],
        ["Source Name", record.source_name],
        ["Timezone", record.record_timezone],
        ["Source URL", record.source_url],
        ["Source Updated At", formatKST(record.source_time)],
        ["First Fetched At", formatKST(record.first_fetched_at)],
        ["Last Fetched At", formatKST(record.fetched_at)]
    ];

    fields.forEach(([label, value]) => {

        const item = document.createElement("div");
        item.className = "record-information-item";

        const name = document.createElement("span");
        name.className = "record-information-label";
        name.textContent = label;

        const content = document.createElement("div");
        content.className = "record-information-value";

        if (label === "Source URL") {

            item.classList.add("record-information-wide");

            try {

                const url = new URL(value);

                if (url.protocol !== "https:") {
                    throw new Error("Unsupported URL");
                }

                const link = document.createElement("a");

                link.href = url.href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                link.textContent = value;

                content.appendChild(link);

            } catch {

                content.textContent = value ?? "--";

            }

        } else {

            content.textContent = value ?? "--";

        }

        if (label === "Value") {
            content.classList.add("record-highlight-value");
        }

        item.append(name, content);
        container.appendChild(item);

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

    renderHighlightedJSON(normalized);
}


// =========================
// RECORD TABLE
// =========================

function renderRecords(records) {

    const tbody = document.getElementById("record-table-body");

    tbody.replaceChildren();

    setText(
        "record-count",
        `${records.length} / ${allRecords.length} Records`
    );

    if (records.length === 0) {

        showTableMessage(
            allRecords.length === 0
                ? "저장된 데이터가 없습니다."
                : "검색 조건에 해당하는 기록이 없습니다."
        );

        return;

    }

    records.forEach(record => {

        const row = document.createElement("tr");

        const isSelected =
            record.reading_id === selectedRecordId;

        const isLatest =
            record.reading_id === latestRecordId;

        if (isSelected) {
            row.classList.add("record-selected");
        }

        // ID
        const idCell = createCell(record.reading_id);
        idCell.className = "record-id-cell";

        row.appendChild(idCell);

        // Record Date
        const dateCell = document.createElement("td");

        const dateGroup = document.createElement("div");
        dateGroup.className = "record-date-group";

        const dateText = document.createElement("span");
        dateText.textContent = record.record_date;

        dateGroup.appendChild(dateText);

        if (isLatest) {

            const latestBadge = document.createElement("span");

            latestBadge.className = "record-latest-badge";
            latestBadge.textContent = "LATEST";

            dateGroup.appendChild(latestBadge);

        }

        dateCell.appendChild(dateGroup);
        row.appendChild(dateCell);

        // Value
        const valueCell = createCell(
            record.normalized_value.toLocaleString("ko-KR")
        );

        valueCell.className = "record-value-cell";

        row.appendChild(valueCell);

        // Unit
        row.appendChild(createCell(record.unit));

        // Source
        const sourceCell = createCell(record.source_name);
        sourceCell.className = "record-source-cell";

        row.appendChild(sourceCell);

        // Fetched At
        row.appendChild(
            createCell(formatKST(record.fetched_at))
        );

        // Detail Button
        const actionCell = document.createElement("td");
        const button = document.createElement("button");

        button.type = "button";
        button.className = isSelected
            ? "button record-view-button is-selected"
            : "button record-view-button";

        button.textContent = isSelected
            ? "Selected"
            : "View";

        button.setAttribute(
            "aria-pressed",
            String(isSelected)
        );

        button.addEventListener("click", () => {

            selectedRecordId = record.reading_id;

            showRecordDetail(record);

            applyRecordFilters();

        });

        actionCell.appendChild(button);
        row.appendChild(actionCell);

        tbody.appendChild(row);

    });

}

// =========================
// RECORD SEARCH & SORT
// =========================

function applyRecordFilters() {

    const keyword = document
        .getElementById("record-search")
        .value
        .trim()
        .toLowerCase();

    const sortOrder = document
        .getElementById("record-sort")
        .value;

    const filtered = allRecords.filter(record => {

        const searchableText = [
            record.reading_id,
            record.record_date,
            record.normalized_value,
            record.normalized_value.toLocaleString("ko-KR"),
            record.unit,
            record.source_name,
            record.signal_id,
            formatKST(record.fetched_at)
        ].join(" ").toLowerCase();

        return searchableText.includes(keyword);

    });

    filtered.sort((a, b) => {

        return sortOrder === "asc"
            ? a.record_date.localeCompare(b.record_date)
            : b.record_date.localeCompare(a.record_date);

    });

    renderRecords(filtered);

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

    resetRecordJSON();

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

        allRecords = records;

        latestRecordId = records[0]?.reading_id ?? null;

        selectedRecordId = latestRecordId;

        if (records.length > 0) {
            showRecordDetail(records[0]);
        }

        applyRecordFilters();

    } catch (error) {
        allRecords = [];
        selectedRecordId = null;
        latestRecordId = null;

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

document.getElementById("record-search")
    .addEventListener("input", applyRecordFilters);

document.getElementById("record-sort")
    .addEventListener("change", applyRecordFilters);

document.getElementById("copy-record-json")
    .addEventListener("click", async () => {

        if (!currentRecordJSON) return;

        try {

            await navigator.clipboard.writeText(
                currentRecordJSON
            );

            setText(
                "record-json-message",
                "JSON 데이터가 복사되었습니다."
            );

        } catch {

            setText(
                "record-json-message",
                "복사할 수 없습니다. JSON을 직접 선택해 복사해 주세요."
            );

        }

    });


document.getElementById("toggle-record-json")
    .addEventListener("click", () => {

        const json = document.getElementById("record-json");
        const button = document.getElementById("toggle-record-json");

        json.hidden = !json.hidden;

        button.textContent = json.hidden
            ? "Expand"
            : "Collapse";

        button.setAttribute(
            "aria-expanded",
            String(!json.hidden)
        );

    });

loadRecords();
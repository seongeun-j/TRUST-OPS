const themeToggle = document.getElementById("theme-toggle");
const clock = document.getElementById("system-clock");

const moonIcon = `
<svg viewBox="0 0 24 24" fill="none"
     stroke="currentColor" stroke-width="1.8"
     stroke-linecap="round" stroke-linejoin="round"
     aria-hidden="true">
    <path d="M20.9 13.35A9 9 0 0 1 10.65 3.1
             9 9 0 1 0 20.9 13.35Z"/>
</svg>
`;

const sunIcon = `
<svg viewBox="0 0 24 24" fill="none"
     stroke="currentColor" stroke-width="1.8"
     stroke-linecap="round"
     aria-hidden="true">
    <circle cx="12" cy="12" r="4"/>
    <path d="M12 2V4 M12 20V22
             M2 12H4 M20 12H22
             M4.9 4.9L6.3 6.3
             M17.7 17.7L19.1 19.1
             M4.9 19.1L6.3 17.7
             M17.7 6.3L19.1 4.9"/>
</svg>
`;

function updateThemeButton() {
    const isDark =
        document.documentElement.dataset.theme === "dark";

    themeToggle.innerHTML = isDark ? sunIcon : moonIcon;

    const label = isDark
        ? "Switch to light mode"
        : "Switch to dark mode";

    themeToggle.setAttribute("aria-label", label);
    themeToggle.title = label;
}

themeToggle.addEventListener("click", () => {
    const currentTheme =
        document.documentElement.dataset.theme;

    const nextTheme =
        currentTheme === "dark" ? "light" : "dark";

    document.documentElement.dataset.theme = nextTheme;

    try {
        localStorage.setItem("trust-theme", nextTheme);
    } catch (error) {}

    updateThemeButton();
});

const clockFormatter = new Intl.DateTimeFormat("ko-KR", {
    timeZone: "Asia/Seoul",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
});

function updateClock() {
    clock.textContent =
        clockFormatter.format(new Date()) + " KST";
}

updateThemeButton();
updateClock();

setInterval(updateClock, 1000);
const themeToggle = document.getElementById("theme-toggle");
const clock = document.getElementById("system-clock");

function updateThemeButton() {
    const theme = document.documentElement.dataset.theme;

    themeToggle.textContent =
        theme === "dark" ? "Light Mode" : "Dark Mode";
}

themeToggle.addEventListener("click", () => {
    const currentTheme = document.documentElement.dataset.theme;

    const nextTheme =
        currentTheme === "dark" ? "light" : "dark";

    document.documentElement.dataset.theme = nextTheme;

    try {
        localStorage.setItem("trust-theme", nextTheme);
    } catch (error) {}

    updateThemeButton();
});

function updateClock() {
    const formatter = new Intl.DateTimeFormat("ko-KR", {
        timeZone: "Asia/Seoul",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
    });

    clock.textContent = formatter.format(new Date()) + " KST";
}

updateThemeButton();
updateClock();

setInterval(updateClock, 1000);
// Auto-dismiss flash messages after a few seconds for a cleaner feel
document.addEventListener("DOMContentLoaded", () => {
    const flashes = document.querySelectorAll(".flash");
    flashes.forEach((f, i) => {
        setTimeout(() => {
            f.style.transition = "opacity 0.4s ease";
            f.style.opacity = "0";
            setTimeout(() => f.remove(), 400);
        }, 6000 + i * 300);
    });
});

/* CampusConnect client-side progressive enhancements */

(function () {
  "use strict";

  const THEME_KEY = "campusconnect-theme";

  function applyTheme(theme) {
    const safeTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-bs-theme", safeTheme);
    const buttons = document.querySelectorAll("[data-theme-toggle]");
    buttons.forEach((btn) => {
      const icon = btn.querySelector("i");
      if (icon) {
        icon.className = safeTheme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
      }
      btn.setAttribute(
        "aria-label",
        safeTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"
      );
      btn.setAttribute(
        "title",
        safeTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"
      );
    });
  }

  // Restore saved theme immediately on DOM ready
  function initTheme() {
    let saved = "light";
    try {
      saved = localStorage.getItem(THEME_KEY) || "light";
    } catch (_err) {
      saved = "light";
    }
    applyTheme(saved);

    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-bs-theme");
        const next = current === "dark" ? "light" : "dark";
        try {
          localStorage.setItem(THEME_KEY, next);
        } catch (_err) {
          // Ignore storage errors (e.g., strict privacy mode)
        }
        applyTheme(next);
      });
    });
  }

  // Optional password visibility toggle for auth forms
  function initPasswordToggles() {
    document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-toggle-password");
        const input = targetId ? document.getElementById(targetId) : null;
        if (!input) return;
        const isPassword = input.type === "password";
        input.type = isPassword ? "text" : "password";
        const icon = btn.querySelector("i");
        if (icon) {
          icon.className = isPassword ? "bi bi-eye-slash" : "bi bi-eye";
        }
        btn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
      });
    });
  }

  // Prevent accidental double submissions and show subtle loading state
  function initFormLoadingStates() {
    document.querySelectorAll("form[data-loading-form]").forEach((form) => {
      form.addEventListener("submit", () => {
        const submitBtn = form.querySelector("button[type='submit'], input[type='submit']");
        if (!submitBtn || submitBtn.disabled) return;
        submitBtn.disabled = true;
        if (submitBtn.tagName === "BUTTON") {
          submitBtn.dataset.originalHtml = submitBtn.innerHTML;
          submitBtn.innerHTML =
            '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Working...';
        }
      });
    });
  }

  // Render Application Progress chart on the dashboard (if data exists)
  function initDashboardChart() {
    const canvas = document.getElementById("applicationProgressChart");
    const dataEl = document.getElementById("applicationChartData");
    if (!canvas || !dataEl || typeof Chart === "undefined") return;

    let payload;
    try {
      payload = JSON.parse(dataEl.textContent || "{}");
    } catch (_err) {
      return;
    }

    const labels = Array.isArray(payload.labels) ? payload.labels : [];
    const values = Array.isArray(payload.values) ? payload.values : [];
    const total = values.reduce((acc, n) => acc + Number(n || 0), 0);
    if (total === 0) return;

    const isDark = document.documentElement.getAttribute("data-bs-theme") === "dark";
    const textColor = isDark ? "#cbd5e1" : "#334155";

    new Chart(canvas, {
      type: "doughnut",
      data: {
        labels: labels,
        datasets: [
          {
            data: values,
            backgroundColor: [
              "#6366f1", // Saved (Indigo)
              "#7c3aed", // Applied (Purple)
              "#0ea5e9", // Shortlisted (Sky)
              "#f59e0b", // Interview Scheduled (Amber)
              "#10b981", // Selected (Emerald)
              "#ef4444", // Rejected (Red)
            ],
            borderWidth: 2,
            borderColor: isDark ? "#111827" : "#ffffff",
            hoverOffset: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              color: textColor,
              padding: 14,
              usePointStyle: true,
              font: { size: 12 },
            },
          },
        },
      },
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initPasswordToggles();
    initFormLoadingStates();
    initDashboardChart();
  });
})();

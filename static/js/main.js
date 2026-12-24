(function () {
  const root = document.documentElement;
  const themeToggle = document.getElementById("themeToggle");
  const setTheme = (theme) => {
    root.dataset.theme = theme;
    localStorage.setItem("tipkodes-theme", theme);
    if (themeToggle) {
      const icon = themeToggle.querySelector("i");
      if (icon) icon.className = theme === "light" ? "bi bi-moon-stars" : "bi bi-sun";
    }
  };
  setTheme(localStorage.getItem("tipkodes-theme") || "light");
  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      setTheme(root.dataset.theme === "light" ? "dark" : "light");
    });
  }

  const nav = document.querySelector(".lab-navbar");
  const updateNav = () => {
    if (!nav) return;
    nav.classList.toggle("nav-scrolled", window.scrollY > 10);
  };
  updateNav();
  window.addEventListener("scroll", updateNav, { passive: true });

  document.querySelectorAll(".reaction-panel").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      const submitter = event.submitter;
      if (!submitter || !window.fetch) return;

      event.preventDefault();
      const formData = new FormData(form);
      formData.set(submitter.name, submitter.value);
      submitter.disabled = true;

      try {
        const response = await fetch(form.action, {
          method: "POST",
          body: formData,
          headers: { "X-Requested-With": "XMLHttpRequest" },
        });
        if (!response.ok) throw new Error("Reaction request failed");
        const data = await response.json();
        if (!data.summary) return;

        Object.entries(data.summary).forEach(([reaction, total]) => {
          const count = form.querySelector(`[data-reaction-count="${reaction}"]`);
          if (count) count.textContent = total;
        });
      } catch (error) {
        const fallback = document.createElement("input");
        fallback.type = "hidden";
        fallback.name = submitter.name;
        fallback.value = submitter.value;
        form.appendChild(fallback);
        form.submit();
      } finally {
        submitter.disabled = false;
      }
    });
  });

  if (window.hljs) {
    document.querySelectorAll("pre code").forEach((block) => window.hljs.highlightElement(block));
  }

  document.querySelectorAll(".code-copy-btn").forEach((button) => {
    button.addEventListener("click", async () => {
      const wrapper = button.closest(".code-block-wrap");
      const code = wrapper ? wrapper.querySelector("code") : null;
      if (!code) return;
      const text = code.textContent || "";
      const originalHtml = button.innerHTML;
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          const textarea = document.createElement("textarea");
          textarea.value = text;
          textarea.setAttribute("readonly", "");
          textarea.style.position = "fixed";
          textarea.style.top = "-1000px";
          textarea.style.left = "-1000px";
          document.body.appendChild(textarea);
          textarea.focus();
          textarea.select();
          textarea.setSelectionRange(0, textarea.value.length);
          const copied = document.execCommand("copy");
          textarea.remove();
          if (!copied) throw new Error("Copy command failed");
        }
        button.innerHTML = '<i class="bi bi-check2"></i><span class="visually-hidden">Copied</span>';
        button.setAttribute("aria-label", "Copied");
        button.setAttribute("title", "Copied");
        button.disabled = true;
        setTimeout(() => {
          button.innerHTML = originalHtml;
          button.setAttribute("aria-label", "Copy code");
          button.setAttribute("title", "Copy code");
          button.disabled = false;
        }, 1400);
      } catch (error) {
        button.innerHTML = '<i class="bi bi-exclamation-triangle"></i><span class="visually-hidden">Copy failed</span>';
        button.setAttribute("aria-label", "Copy failed");
        button.setAttribute("title", "Copy failed");
        setTimeout(() => {
          button.innerHTML = originalHtml;
          button.setAttribute("aria-label", "Copy code");
          button.setAttribute("title", "Copy code");
        }, 1400);
      }
    });
  });
})();

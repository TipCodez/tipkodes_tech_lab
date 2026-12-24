(() => {
  const list = document.getElementById("project-order-list");
  const status = document.getElementById("project-order-status");
  if (!list || !status) return;

  let dragged = null;
  const rows = () => Array.from(list.children);

  function updateControls() {
    const items = rows();
    items.forEach((item, index) => {
      item.querySelector('[data-move="up"]').setAttribute("aria-disabled", index === 0);
      item.querySelector('[data-move="down"]').setAttribute("aria-disabled", index === items.length - 1);
    });
  }

  function announce(item) {
    const items = rows();
    const title = item.querySelector("strong").textContent;
    status.textContent = `${title}: position ${items.indexOf(item) + 1} of ${items.length}.`;
  }

  list.addEventListener("click", (event) => {
    const button = event.target.closest("[data-move]");
    if (!button || button.getAttribute("aria-disabled") === "true") return;
    const item = button.closest(".project-order-item");
    if (button.dataset.move === "up" && item.previousElementSibling) {
      list.insertBefore(item, item.previousElementSibling);
    } else if (button.dataset.move === "down" && item.nextElementSibling) {
      list.insertBefore(item.nextElementSibling, item);
    }
    button.focus();
    updateControls();
    announce(item);
  });

  list.addEventListener("dragstart", (event) => {
    const handle = event.target.closest(".project-order-handle");
    if (!handle) return;
    dragged = handle.closest(".project-order-item");
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", dragged.querySelector("strong").textContent);
    dragged.classList.add("is-dragging");
  });

  list.addEventListener("dragover", (event) => {
    if (!dragged) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    const target = event.target.closest(".project-order-item");
    if (!target || target === dragged) return;
    const bounds = target.getBoundingClientRect();
    if (event.clientY < bounds.top + bounds.height / 2) {
      list.insertBefore(dragged, target);
    } else {
      list.insertBefore(dragged, target.nextElementSibling);
    }
  });

  list.addEventListener("drop", (event) => {
    if (dragged) event.preventDefault();
  });
  list.addEventListener("dragend", () => {
    if (!dragged) return;
    dragged.classList.remove("is-dragging");
    updateControls();
    announce(dragged);
    dragged = null;
  });

  updateControls();
})();

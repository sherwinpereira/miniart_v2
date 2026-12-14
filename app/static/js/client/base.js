(() => {
  "use strict";
  const nav = document.getElementById("primary-nav");
  const menu = document.getElementById("menu-toggle");
  const dialog = document.getElementById("enquiry-dialog");
  const number = document.body.dataset.whatsappNumber || "";
  let opener = null;

  function closeMenu() {
    nav.classList.remove("is-open");
    menu.setAttribute("aria-expanded", "false");
    menu.setAttribute("aria-label", "Open navigation");
  }

  menu.addEventListener("click", () => {
    const open = nav.classList.toggle("is-open");
    menu.setAttribute("aria-expanded", String(open));
    menu.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
  });

  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && nav.classList.contains("is-open")) {
      closeMenu();
      menu.focus();
    }
  });

  function showEnquiry(message, source) {
    // A configured, validated business number opens WhatsApp. Otherwise
    // provide a useful copyable message without inventing a destination.
    if (/^[1-9][0-9]{7,14}$/.test(number)) {
      window.location.assign("https://wa.me/" + number + "?text=" + encodeURIComponent(message));
      return;
    }
    opener = source || document.activeElement;
    document.getElementById("enquiry-message").value = message;
    document.getElementById("copy-status").textContent = "";
    if (!dialog.open) dialog.showModal();
    dialog.querySelector("[data-close-dialog]").focus();
  }

  document.addEventListener("click", event => {
    const enquiry = event.target.closest("[data-enquiry-message]");
    if (enquiry) showEnquiry(enquiry.dataset.enquiryMessage, enquiry);
    if (event.target.closest("[data-close-dialog]") || event.target === dialog) {
      if (dialog.open) dialog.close();
    }
    if (event.target.closest("#primary-nav a")) closeMenu();

    const thumbnail = event.target.closest("[data-image]");
    if (thumbnail) {
      const image = document.getElementById("main-product-image");
      if (!image) return;
      image.src = thumbnail.dataset.image;
      document.querySelectorAll("[data-image]").forEach(button => {
        button.setAttribute("aria-pressed", String(button === thumbnail));
      });
    }
  });

  dialog.addEventListener("close", () => {
    if (opener?.isConnected) opener.focus();
    opener = null;
  });

  document.getElementById("copy-message").addEventListener("click", async () => {
    const input = document.getElementById("enquiry-message");
    const status = document.getElementById("copy-status");
    try {
      await navigator.clipboard.writeText(input.value);
      status.textContent = "Message copied.";
    } catch {
      input.focus();
      input.select();
      status.textContent = "Select and copy the prepared message.";
    }
  });

  // The contact form never submits details to Flask or stores them.
  // Without JS it stays hidden; the regular WhatsApp links still work.
  document.querySelectorAll("[data-contact-form]").forEach(form => {
    form.hidden = false;
    form.addEventListener("submit", event => {
      event.preventDefault();
      const data = new FormData(form);
      const name = String(data.get("name") || "").trim();
      const message = String(data.get("message") || "").trim();
      if (!name || !message) {
        const field = !name ? form.elements.name : form.elements.message;
        field.value = "";
        field.reportValidity();
        return;
      }
      showEnquiry("Hello MINIART! My name is " + name + ".\n\nI'm interested in: " + data.get("type") + "\n\n" + message + "\n\nThank you!", form.querySelector("button[type=submit]"));
    });
  });
})();

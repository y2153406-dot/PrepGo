/**
 * PrepGo Dashboard interactivity: PDF resume upload, deletion & interview start.
 */
(function () {
  const uploadForm = document.getElementById("resume-upload-form");
  const fileInput = document.getElementById("resume-file");
  const titleInput = document.getElementById("resume-title");
  const dropzone = document.getElementById("resume-dropzone");
  const fileLabel = document.getElementById("resume-file-label");
  const uploadBtn = document.getElementById("upload-resume-btn");
  const uploadFeedback = document.getElementById("upload-feedback");
  const resumeList = document.getElementById("resume-list");
  const resumeSelect = document.getElementById("session-resume");
  const emptyResumes = document.getElementById("empty-resumes-state");

  const startForm = document.getElementById("start-session-form");
  const startBtn = document.getElementById("start-session-btn");
  const startFeedback = document.getElementById("start-feedback");
  const roleSelect = document.getElementById("target-role-select");
  const customRoleWrap = document.getElementById("custom-role-wrap");
  const customRoleInput = document.getElementById("custom-role-input");
  const customRoleValue = startForm?.dataset.customRoleValue || "__custom__";
  const roleChips = document.querySelectorAll("[data-role-chip]");

  function showAlert(el, message, type = "danger") {
    if (!el) return;
    el.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show py-2 px-3 small mb-0 mt-3" role="alert">
      ${escapeHtml(message)}
      <button type="button" class="btn-close btn-sm" data-bs-dismiss="alert" aria-label="Close"></button>
    </div>`;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str || "";
    return div.innerHTML;
  }

  function setFileLabel(file) {
    if (!fileLabel) return;
    if (file) {
      const sizeKb = Math.max(1, Math.round(file.size / 1024));
      fileLabel.innerHTML = `<i class="bi bi-file-earmark-pdf-fill text-danger me-1"></i> <strong>${escapeHtml(file.name)}</strong> (${sizeKb} KB)`;
    } else {
      fileLabel.innerHTML = `Click to choose a PDF or drag &amp; drop it here`;
    }
  }

  // Dropzone UX
  if (dropzone && fileInput) {
    dropzone.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", () => setFileLabel(fileInput.files[0]));

    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("is-dragover");
      });
    });
    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("is-dragover");
      });
    });
    dropzone.addEventListener("drop", (e) => {
      const dropped = e.dataTransfer?.files?.[0];
      if (dropped) {
        const dt = new DataTransfer();
        dt.items.add(dropped);
        fileInput.files = dt.files;
        setFileLabel(dropped);
      }
    });
  }

  function syncRoleChipState(selectedRole) {
    roleChips.forEach((chip) => {
      const isMatch = chip.getAttribute("data-role-chip") === selectedRole;
      chip.classList.toggle("is-active", isMatch);
    });
  }

  function toggleCustomRoleInput(focusInput = false) {
    const isCustom = roleSelect?.value === customRoleValue;
    if (customRoleWrap) {
      customRoleWrap.classList.toggle("d-none", !isCustom);
      if (isCustom && focusInput && customRoleInput) {
        customRoleInput.focus();
      }
    }
    if (customRoleInput) {
      customRoleInput.required = Boolean(isCustom);
    }
    syncRoleChipState(isCustom ? "" : roleSelect?.value || "");
  }

  roleSelect?.addEventListener("change", () => toggleCustomRoleInput(true));

  // Role suggestion chips
  roleChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const value = chip.getAttribute("data-role-chip") || "";
      if (!roleSelect) return;
      const optionExists = Array.from(roleSelect.options).some((opt) => opt.value === value);
      if (optionExists) {
        roleSelect.value = value;
        toggleCustomRoleInput(false);
      } else {
        roleSelect.value = customRoleValue;
        toggleCustomRoleInput(false);
        if (customRoleInput) customRoleInput.value = value;
      }
    });
  });

  // Upload PDF resume via DRF API
  if (uploadForm) {
    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const file = fileInput?.files?.[0];
      if (!file) {
        showAlert(uploadFeedback, "Please select a PDF resume file first.", "warning");
        return;
      }
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        showAlert(uploadFeedback, "Only .pdf files are supported.", "danger");
        return;
      }

      const formData = new FormData();
      formData.append("file", file);
      if (titleInput?.value.trim()) {
        formData.append("title", titleInput.value.trim());
      }

      const originalBtn = uploadBtn.innerHTML;
      uploadBtn.disabled = true;
      uploadBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Parsing PDF...`;
      uploadFeedback.innerHTML = "";

      try {
        const data = await window.PrepGo.fetchJSON("/api/resumes/upload/", {
          method: "POST",
          body: formData,
        });
        const r = data.resume;
        showAlert(
          uploadFeedback,
          data.warning ? `${data.message} ${data.warning}` : data.message,
          data.warning ? "warning" : "success"
        );

        // Add to dropdown & select it automatically
        if (resumeSelect) {
          const opt = document.createElement("option");
          opt.value = r.id;
          opt.textContent = `${r.title} (${r.char_count} chars extracted)`;
          opt.selected = true;
          resumeSelect.insertBefore(opt, resumeSelect.children[1] || null);
        }

        // Add to resume list UI
        if (emptyResumes) emptyResumes.remove();
        if (resumeList) {
          const item = document.createElement("div");
          item.className = "d-flex align-items-center justify-content-between p-2 px-3 rounded-3 border bg-light mb-2";
          item.dataset.resumeId = r.id;
          item.innerHTML = `
            <div class="min-w-0 me-2">
              <div class="fw-semibold small text-truncate">
                <i class="bi bi-file-earmark-pdf-fill text-danger me-1"></i>${escapeHtml(r.title)}
              </div>
              <div class="text-muted" style="font-size: 0.72rem;">${r.char_count} chars extracted · just now</div>
            </div>
            <button type="button" class="btn btn-sm btn-link text-danger p-1 js-delete-resume" data-id="${r.id}" title="Delete resume">
              <i class="bi bi-trash"></i>
            </button>
          `;
          resumeList.prepend(item);
        }

        uploadForm.reset();
        setFileLabel(null);
      } catch (err) {
        showAlert(uploadFeedback, err.message, "danger");
      } finally {
        uploadBtn.disabled = false;
        uploadBtn.innerHTML = originalBtn;
      }
    });
  }

  // Delete resume handler (delegated)
  if (resumeList) {
    resumeList.addEventListener("click", async (e) => {
      const btn = e.target.closest(".js-delete-resume");
      if (!btn) return;
      const id = btn.dataset.id;
      if (!id) return;
      btn.disabled = true;
      try {
        await window.PrepGo.fetchJSON(`/api/resumes/${id}/`, { method: "DELETE" });
        const row = resumeList.querySelector(`[data-resume-id="${id}"]`);
        if (row) row.remove();
        if (resumeSelect) {
          const opt = resumeSelect.querySelector(`option[value="${id}"]`);
          if (opt) opt.remove();
        }
      } catch (err) {
        showAlert(uploadFeedback, err.message, "danger");
        btn.disabled = false;
      }
    });
  }

  // Start mock interview session via DRF API
  if (startForm) {
    startForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const selectedRole = roleSelect?.value || "";
      const targetRole =
        selectedRole === customRoleValue
          ? (customRoleInput?.value || "").trim()
          : selectedRole.trim();
      const language = document.getElementById("language")?.value || "en";
      const difficulty = document.getElementById("difficulty")?.value || "medium";
      const totalQuestions = parseInt(document.getElementById("total-questions")?.value || "5", 10);
      const resumeVal = resumeSelect?.value || "";

      if (!targetRole) {
        showAlert(
          startFeedback,
          selectedRole === customRoleValue
            ? "Please enter your custom role name."
            : "Please select a target role or choose 'Other / Custom Role'.",
          "warning"
        );
        if (selectedRole === customRoleValue) {
          customRoleInput?.focus();
        } else {
          roleSelect?.focus();
        }
        return;
      }

      const originalBtn = startBtn.innerHTML;
      startBtn.disabled = true;
      startBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Preparing Interviewer...`;
      startFeedback.innerHTML = "";

      try {
        const payload = {
          target_role: targetRole,
          language,
          difficulty,
          total_questions: totalQuestions,
          resume_id: resumeVal ? parseInt(resumeVal, 10) : null,
        };
        const data = await window.PrepGo.fetchJSON("/api/sessions/start/", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        window.location.href = data.redirect_url;
      } catch (err) {
        showAlert(startFeedback, err.message, "danger");
        startBtn.disabled = false;
        startBtn.innerHTML = originalBtn;
      }
    });
  }
})();

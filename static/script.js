const MAX_FILE_SIZE = 5 * 1024 * 1024;
const ALLOWED_EXTENSIONS = ["pdf", "docx"];
const RING_CIRCUMFERENCE = 2 * Math.PI * 52;

const form = document.getElementById("analyze-form");
const fileInput = document.getElementById("resume");
const fileDrop = document.querySelector(".file-drop");
const fileLabel = document.getElementById("file-label");
const jobDescriptionInput = document.getElementById("job-description");
const errorBox = document.getElementById("error-box");
const analyzeBtn = document.getElementById("analyze-btn");
const btnSpinner = document.getElementById("btn-spinner");
const btnText = document.getElementById("btn-text");
const resultsSection = document.getElementById("results");
const ringProgress = document.getElementById("ring-progress");
const scoreNumber = document.getElementById("score-number");
const scoreCaption = document.getElementById("score-caption");
const matchedSkillsList = document.getElementById("matched-skills");
const missingSkillsList = document.getElementById("missing-skills");
const suggestionsList = document.getElementById("suggestions-list");

ringProgress.style.strokeDasharray = RING_CIRCUMFERENCE;
ringProgress.style.strokeDashoffset = RING_CIRCUMFERENCE;

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

function setLoading(isLoading) {
  analyzeBtn.disabled = isLoading;
  btnSpinner.hidden = !isLoading;
  btnText.textContent = isLoading ? "Analyzing..." : "Analyze";
}

function updateFileLabel(file) {
  fileLabel.textContent = file
    ? `${file.name} (${(file.size / (1024 * 1024)).toFixed(2)} MB)`
    : "Choose a file or drag and drop it here";
}

function renderSkills(listEl, skills, emptyText) {
  listEl.textContent = "";
  if (!skills.length) {
    const li = document.createElement("li");
    li.className = "empty-note";
    li.textContent = emptyText;
    listEl.appendChild(li);
    return;
  }
  skills.forEach((skill) => {
    const li = document.createElement("li");
    li.textContent = skill;
    listEl.appendChild(li);
  });
}

function renderResults(data) {
  const score = Math.max(0, Math.min(100, Number(data.score) || 0));
  const offset = RING_CIRCUMFERENCE * (1 - score / 100);

  let color = "#dc2626";
  let caption = "Low match — significant skills from the job description are missing.";
  if (score >= 75) {
    color = "#16a34a";
    caption = "Strong match based on the skills found in both texts.";
  } else if (score >= 50) {
    color = "#d97706";
    caption = "Moderate match — targeted updates could strengthen your fit.";
  }

  scoreNumber.textContent = String(score);
  scoreCaption.textContent = caption;
  ringProgress.style.stroke = color;
  ringProgress.style.strokeDashoffset = offset;

  renderSkills(matchedSkillsList, data.matched_skills || [], "No matched skills found");
  renderSkills(missingSkillsList, data.missing_skills || [], "No missing skills found");

  suggestionsList.textContent = "";
  (data.suggestions || []).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    suggestionsList.appendChild(li);
  });

  resultsSection.hidden = false;
  resultsSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

fileInput.addEventListener("change", () => {
  clearError();
  updateFileLabel(fileInput.files[0]);
});

["dragenter", "dragover"].forEach((evt) => {
  fileDrop.addEventListener(evt, (e) => {
    e.preventDefault();
    fileDrop.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((evt) => {
  fileDrop.addEventListener(evt, (e) => {
    e.preventDefault();
    fileDrop.classList.remove("dragover");
  });
});

fileDrop.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  if (file) {
    const dt = new DataTransfer();
    dt.items.add(file);
    fileInput.files = dt.files;
    clearError();
    updateFileLabel(file);
  }
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  const file = fileInput.files[0];
  const jobDescription = jobDescriptionInput.value.trim();

  if (!file) {
    showError("Please upload a resume file (PDF or DOCX).");
    return;
  }

  const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    showError("Unsupported file type. Please upload a PDF or DOCX file.");
    return;
  }

  if (file.size === 0) {
    showError("The selected file is empty.");
    return;
  }

  if (file.size > MAX_FILE_SIZE) {
    showError("File is too large. Maximum allowed size is 5 MB.");
    return;
  }

  if (!jobDescription) {
    showError("Please paste a job description.");
    return;
  }

  const formData = new FormData();
  formData.append("resume", file);
  formData.append("job_description", jobDescription);

  setLoading(true);
  resultsSection.hidden = true;

  try {
    const res = await fetch("/analyze", {
      method: "POST",
      body: formData,
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) {
      showError(payload.error || "Analysis failed. Please try again.");
      return;
    }
    renderResults(payload);
  } catch {
    showError("Network error. Make sure the server is running and try again.");
  } finally {
    setLoading(false);
  }
});

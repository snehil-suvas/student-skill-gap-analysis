const studentSelect = document.getElementById("studentSelect");
const roleSelect = document.getElementById("roleSelect");
const quizSkillSelect = document.getElementById("quizSkillSelect");
const analyticsBranchFilter = document.getElementById("analyticsBranchFilter");
const statusBanner = document.getElementById("statusBanner");
const gapTableBody = document.getElementById("gapTableBody");
const recommendationsList = document.getElementById("recommendationsList");
const roleComparisonList = document.getElementById("roleComparisonList");

let quizTimerInterval = null;
let quizSecondsRemaining = 0;
let quizTotalSeconds = 0;
let activeQuizQuestionCount = 0;
let currentRecommendations = [];
let currentPlanFilter = "All";

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function showBanner(message) {
  statusBanner.textContent = message;
  statusBanner.classList.remove("hidden");
}

function hideBanner() {
  statusBanner.classList.add("hidden");
}

function showToast(message, isError = false) {
  const container = document.getElementById("toastContainer");
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " toast-error" : ""}`;
  toast.textContent = message;
  container.appendChild(toast);

  while (container.children.length > 3) {
    container.removeChild(container.firstChild);
  }

  setTimeout(() => {
    toast.remove();
  }, 2800);
}

function formatClock(totalSeconds) {
  const safe = Math.max(0, Number(totalSeconds) || 0);
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

function countAnsweredQuestions() {
  const boxes = document.querySelectorAll("#quizContainer .question-box");
  let answered = 0;
  boxes.forEach((box) => {
    if (box.querySelector('input[type="radio"]:checked')) {
      answered += 1;
    }
  });
  return answered;
}

function updateQuizTimerMeta(statusLabel = "Timer active") {
  const meta = document.getElementById("quizTimerMeta");
  if (!meta) return;
  const answered = countAnsweredQuestions();
  meta.textContent = `${answered} of ${activeQuizQuestionCount} answered · ${statusLabel}`;
}

function stopQuizTimer() {
  if (quizTimerInterval !== null) {
    clearInterval(quizTimerInterval);
    quizTimerInterval = null;
  }
}

function startQuizTimer(totalSeconds, questionCount, onExpire) {
  stopQuizTimer();
  quizTotalSeconds = totalSeconds;
  quizSecondsRemaining = totalSeconds;
  activeQuizQuestionCount = questionCount;

  const timerBar = document.getElementById("quizTimerBar");
  const timerClock = document.getElementById("quizTimerClock");

  updateQuizTimerMeta("Timer active");
  timerClock.textContent = formatClock(quizSecondsRemaining);
  timerBar.classList.remove("hidden", "timer-warning");

  quizTimerInterval = setInterval(() => {
    quizSecondsRemaining -= 1;
    timerClock.textContent = formatClock(quizSecondsRemaining);

    if (quizSecondsRemaining <= 60) {
      timerBar.classList.add("timer-warning");
    }

    if (quizSecondsRemaining <= 0) {
      stopQuizTimer();
      updateQuizTimerMeta("Time expired");
      onExpire();
    }
  }, 1000);
}

function resetQuizView() {
  stopQuizTimer();
  activeQuizQuestionCount = 0;
  document.getElementById("quizTimerBar").classList.add("hidden");
  document.getElementById("quizContainer").innerHTML = "";
  document.getElementById("quizResult").classList.add("hidden");
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "Request failed");
  }
  return payload;
}

function renderStudentOptions(students) {
  studentSelect.innerHTML = students
    .map((s) => `<option value="${s.student_id}">${escapeHtml(s.full_name)} (${escapeHtml(s.branch)})</option>`)
    .join("");
}

function renderGapTable(gaps) {
  if (!gaps.length) {
    gapTableBody.innerHTML = `<tr><td colspan="7" class="muted">Select a target role to compare skills.</td></tr>`;
    return;
  }

  gapTableBody.innerHTML = gaps.map((gap) => {
    const currentLevel = Number(gap.current_level);
    const requiredLevel = Number(gap.required_level);
    const currentPct = Math.min(100, Math.round((currentLevel / 5) * 100));
    const requiredPct = Math.min(100, Math.round((requiredLevel / 5) * 100));

    const badgeClass =
      gap.skill_status === "Ready" ? "badge-ready" :
      gap.skill_status === "Needs Improvement" ? "badge-warn" : "badge-miss";
    const fillClass =
      gap.skill_status === "Ready" ? "fill-ready" :
      gap.skill_status === "Needs Improvement" ? "fill-warn" : "fill-miss";

    const levelOptions = [0, 1, 2, 3, 4, 5]
      .map((n) => `<option value="${n}" ${n === currentLevel ? "selected" : ""}>${n}</option>`)
      .join("");

    return `
      <tr>
        <td><strong>${escapeHtml(gap.skill_name)}</strong></td>
        <td>${escapeHtml(gap.priority)}</td>
        <td>
          <div class="skill-meter-wrap">
            <div class="skill-meter" title="Current ${currentLevel}/5 vs Target ${requiredLevel}/5">
              <div class="skill-meter-fill ${fillClass}" style="width: ${currentPct}%"></div>
              <div class="skill-meter-target" style="left: ${requiredPct}%"></div>
            </div>
            <span class="skill-meter-label">${currentLevel} / ${requiredLevel} target</span>
          </div>
        </td>
        <td>
          <select class="skill-level-select" data-skill-id="${gap.skill_id}" data-skill-name="${escapeHtml(gap.skill_name)}">
            ${levelOptions}
          </select>
        </td>
        <td>${gap.gap_score}</td>
        <td><span class="badge ${badgeClass}">${escapeHtml(gap.skill_status)}</span></td>
        <td class="no-print">
          <button class="btn secondary small take-skill-quiz-btn" type="button" data-skill-id="${gap.skill_id}">Quiz</button>
        </td>
      </tr>
    `;
  }).join("");
}

function renderRoleComparison(roles, targetRoleId) {
  if (!roles.length) {
    roleComparisonList.innerHTML = `<p class="muted">No roles configured yet.</p>`;
    return;
  }

  roleComparisonList.innerHTML = roles.map((r, index) => {
    const isTarget = Number(r.role_id) === Number(targetRoleId);
    const label = index === 0 ? "Best match" : isTarget ? "Current target" : "Click to target";
    return `
      <div class="comparison-item ${isTarget ? "active-role" : ""}" data-role-id="${r.role_id}" data-role-name="${escapeHtml(r.role_name)}" role="button" tabindex="0">
        <div class="comparison-top">
          <span>${escapeHtml(r.role_name)}</span>
          <span>${r.readiness_percent}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width: ${r.readiness_percent}%"></div>
        </div>
        <p class="muted">${r.skills_met}/${r.total_required_skills} skills met &middot; ${label}</p>
      </div>
    `;
  }).join("");
}

function renderRecommendations() {
  const total = currentRecommendations.length;
  const completedCount = currentRecommendations.filter((r) => r.status === "Completed").length;

  document.getElementById("kpiPlanCompleted").textContent = `${completedCount} / ${total}`;
  document.getElementById("planProgressText").textContent = total
    ? `${completedCount} of ${total} study items completed`
    : "No skill gaps left for this role";

  if (total === 0) {
    recommendationsList.innerHTML = `<p class="muted">All required skills for this role are currently met.</p>`;
    return;
  }

  const filtered = currentRecommendations.filter((rec) => {
    if (currentPlanFilter === "Completed") return rec.status === "Completed";
    if (currentPlanFilter === "Pending") return rec.status !== "Completed";
    return true;
  });

  if (filtered.length === 0) {
    recommendationsList.innerHTML = `<p class="muted">No ${currentPlanFilter.toLowerCase()} study items.</p>`;
    return;
  }

  recommendationsList.innerHTML = filtered.map((rec) => {
    const safeUrl = /^https?:\/\//i.test(rec.url) ? rec.url : "#";
    const statusOptions = ["Not Started", "In Progress", "Completed"]
      .map((st) => `<option value="${st}" ${st === rec.status ? "selected" : ""}>${st}</option>`)
      .join("");

    const verifyButton = rec.status === "Completed"
      ? `<button class="btn secondary small no-print take-skill-quiz-btn" type="button" data-skill-id="${rec.skill_id}">Verify</button>`
      : "";

    return `
      <div class="rec-item">
        <div>
          <a href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(rec.title)}</a>
          <p class="muted">${escapeHtml(rec.skill_name)} &middot; ${escapeHtml(rec.difficulty_level)} &middot; ${escapeHtml(rec.resource_type)}</p>
        </div>
        <div class="rec-actions">
          ${verifyButton}
          <select class="plan-status-select" data-resource-id="${rec.resource_id}">
            ${statusOptions}
          </select>
        </div>
      </div>
    `;
  }).join("");
}

function renderAuditLog(entries) {
  const container = document.getElementById("auditLogList");
  if (!entries.length) {
    container.innerHTML = `<p class="muted">No skill updates recorded yet.</p>`;
    return;
  }

  container.innerHTML = entries.map((entry) => `
    <div class="audit-row">
      <span><strong>${escapeHtml(entry.skill_name)}</strong>: ${entry.old_level} &rarr; ${entry.new_level} (${escapeHtml(entry.changed_via)})</span>
      <span class="muted">${escapeHtml(entry.changed_at)}</span>
    </div>
  `).join("");
}

async function loadDashboard() {
  const studentId = studentSelect.value;
  if (!studentId) return;

  const data = await fetchJson(`/api/students/${studentId}/gap`);
  roleSelect.value = data.student.target_role_id ? String(data.student.target_role_id) : "";

  const readiness = data.readiness;
  document.getElementById("readinessRole").textContent = readiness ? readiness.role_name : "No target role selected";
  document.getElementById("readinessScore").textContent = readiness ? `${readiness.readiness_percent}%` : "0%";
  document.getElementById("readinessFill").style.width = readiness ? `${readiness.readiness_percent}%` : "0%";
  document.getElementById("readinessSummary").textContent = readiness
    ? `Weighted readiness for ${readiness.role_name}`
    : "Choose a target career role to view your skill gap.";
  document.getElementById("kpiSkillsMet").textContent = readiness
    ? `${readiness.skills_met} / ${readiness.total_required_skills}`
    : "0 / 0";
  document.getElementById("printMeta").textContent =
    `Student: ${data.student.full_name} (${data.student.branch}, Sem ${data.student.semester}) | Target Role: ${readiness ? readiness.role_name : "None"}`;

  renderGapTable(data.gaps || []);
  renderRoleComparison(data.role_comparison || [], data.student.target_role_id);
  currentRecommendations = data.recommendations || [];
  renderRecommendations();
  renderAuditLog(data.audit_log || []);
}

async function loadAnalytics() {
  const selectedBranch = analyticsBranchFilter.value;
  const query = selectedBranch ? `?branch=${encodeURIComponent(selectedBranch)}` : "";
  const data = await fetchJson(`/api/analytics${query}`);

  const branches = data.branches || [];
  analyticsBranchFilter.innerHTML = `<option value="">All Branches</option>` +
    branches.map((b) => `<option value="${escapeHtml(b)}">${escapeHtml(b)}</option>`).join("");
  if (selectedBranch && branches.includes(selectedBranch)) {
    analyticsBranchFilter.value = selectedBranch;
  }

  const rows = data.rows || [];
  if (!rows.length) {
    document.getElementById("analyticsTableBody").innerHTML = `<tr><td colspan="4" class="muted">No student skill data for this branch yet.</td></tr>`;
    return;
  }

  document.getElementById("analyticsTableBody").innerHTML = rows.map((row) => {
    const barWidth = Math.min(100, Math.round((Number(row.avg_gap) / 5) * 100));
    return `
      <tr>
        <td><strong>${escapeHtml(row.skill_name)}</strong></td>
        <td>${row.students_evaluated}</td>
        <td>${row.students_with_gap}</td>
        <td>
          <div class="analytics-gap-cell">
            <div class="analytics-bar-track">
              <div class="analytics-bar-fill" style="width: ${barWidth}%"></div>
            </div>
            <span>${row.avg_gap}</span>
          </div>
        </td>
      </tr>
    `;
  }).join("");
}

function clearDashboard() {
  document.getElementById("readinessRole").textContent = "No students found";
  document.getElementById("readinessScore").textContent = "0%";
  document.getElementById("readinessFill").style.width = "0%";
  document.getElementById("readinessSummary").textContent = "Add a student or insert a row in MySQL, then click Sync DB.";
  document.getElementById("kpiSkillsMet").textContent = "0 / 0";
  document.getElementById("kpiPlanCompleted").textContent = "0 / 0";
  document.getElementById("planProgressText").textContent = "";
  gapTableBody.innerHTML = "";
  currentRecommendations = [];
  recommendationsList.innerHTML = `<p class="muted">No student selected.</p>`;
  roleComparisonList.innerHTML = "";
  document.getElementById("auditLogList").innerHTML = "";
}

async function syncAll(preserveSelection = true) {
  try {
    hideBanner();
    const previousStudentId = preserveSelection ? studentSelect.value : "";
    const previousQuizSkillId = preserveSelection ? quizSkillSelect.value : "";
    const newRoleSelect = document.getElementById("newRole");
    const previousNewRoleId = preserveSelection ? newRoleSelect.value : "";

    const [roles, skills, students] = await Promise.all([
      fetchJson("/api/roles"),
      fetchJson("/api/skills"),
      fetchJson("/api/students"),
    ]);

    const roleMarkup = roles
      .map((r) => `<option value="${r.role_id}">${escapeHtml(r.role_name)}</option>`)
      .join("");

    roleSelect.innerHTML = `<option value="">-- Select target role --</option>${roleMarkup}`;
    newRoleSelect.innerHTML = roleMarkup;
    if (previousNewRoleId && roles.some((r) => String(r.role_id) === String(previousNewRoleId))) {
      newRoleSelect.value = previousNewRoleId;
    }

    quizSkillSelect.innerHTML = skills
      .map((s) => `<option value="${s.skill_id}">${escapeHtml(s.skill_name)}</option>`)
      .join("");
    if (previousQuizSkillId && skills.some((s) => String(s.skill_id) === String(previousQuizSkillId))) {
      quizSkillSelect.value = previousQuizSkillId;
    }

    renderStudentOptions(students);
    if (students.length === 0) {
      clearDashboard();
    } else {
      const stillExists = students.some((s) => String(s.student_id) === String(previousStudentId));
      studentSelect.value = stillExists ? previousStudentId : String(students[0].student_id);
      await loadDashboard();
    }
    await loadAnalytics();
  } catch (err) {
    showBanner(err.message);
  }
}

async function switchTargetRole(newRoleId, roleLabel) {
  if (!studentSelect.value) return;
  try {
    await fetchJson(`/api/students/${studentSelect.value}/role`, {
      method: "PUT",
      body: JSON.stringify({ target_role_id: newRoleId }),
    });
    await loadDashboard();
    await loadAnalytics();
    showToast(roleLabel ? `Target role set to ${roleLabel}` : "Target role cleared");
  } catch (err) {
    showBanner(err.message);
  }
}

async function startSelectedQuiz() {
  const skillId = quizSkillSelect.value;
  const container = document.getElementById("quizContainer");
  const resultBox = document.getElementById("quizResult");
  stopQuizTimer();
  resultBox.classList.add("hidden");
  document.getElementById("quizTimerBar").classList.add("hidden");

  try {
    const data = await fetchJson(`/api/quiz/${skillId}`);
    if (data.questions.length === 0) {
      container.innerHTML = `<p class="muted">No questions available for this skill yet.</p>`;
      return;
    }

    container.innerHTML = data.questions.map((q, index) => `
      <div class="question-box" data-question-id="${q.question_id}">
        <div class="question-head">
          <strong>Q${index + 1}. ${escapeHtml(q.question_text)}</strong>
          <span class="question-level">${escapeHtml(q.difficulty_level)}</span>
        </div>
        ${["A", "B", "C", "D"].map((opt) => `
          <label>
            <input type="radio" name="q_${q.question_id}" value="${opt}" />
            ${opt}. ${escapeHtml(q[`option_${opt.toLowerCase()}`])}
          </label>
        `).join("")}
        <div class="question-feedback hidden"></div>
      </div>
    `).join("") + `<br><button id="submitQuizBtn" class="btn primary" type="button">Submit Quiz</button>`;

    const timeLimit = Number(data.time_limit_seconds) || data.questions.length * 45;
    startQuizTimer(timeLimit, data.questions.length, () => {
      submitQuizAttempt(skillId, data.questions, { autoSubmitted: true });
    });

    document.getElementById("submitQuizBtn").addEventListener("click", () => {
      submitQuizAttempt(skillId, data.questions, { autoSubmitted: false });
    });
  } catch (err) {
    showBanner(err.message);
  }
}

async function submitQuizAttempt(skillId, questions, { autoSubmitted = false } = {}) {
  const resultBox = document.getElementById("quizResult");
  const submitBtn = document.getElementById("submitQuizBtn");

  if (!studentSelect.value) {
    showBanner("Select or add a student before submitting a quiz.");
    return;
  }

  const answers = {};
  questions.forEach((q) => {
    const checked = document.querySelector(`input[name="q_${q.question_id}"]:checked`);
    if (checked) answers[String(q.question_id)] = checked.value;
  });

  if (!autoSubmitted && Object.keys(answers).length === 0) {
    showBanner("Please answer at least one question before submitting.");
    return;
  }

  stopQuizTimer();
  updateQuizTimerMeta(autoSubmitted ? "Time expired" : "Submitted");
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = "Grading...";
  }
  document.querySelectorAll('#quizContainer input[type="radio"]').forEach((el) => {
    el.disabled = true;
  });

  try {
    hideBanner();
    const elapsedSeconds = Math.max(0, quizTotalSeconds - quizSecondsRemaining);
    const result = await fetchJson(`/api/quiz/${skillId}/submit`, {
      method: "POST",
      body: JSON.stringify({
        student_id: Number(studentSelect.value),
        answers,
      }),
    });

    (result.review || []).forEach((item) => {
      const box = document.querySelector(`#quizContainer .question-box[data-question-id="${item.question_id}"]`);
      if (!box) return;
      const feedback = box.querySelector(".question-feedback");
      box.classList.add(item.is_correct ? "q-correct" : "q-wrong");
      feedback.classList.remove("hidden");
      if (item.is_correct) {
        feedback.classList.add("feedback-correct");
        feedback.textContent = "Correct";
      } else {
        feedback.classList.add("feedback-wrong");
        const chosenText = item.selected_option ? `You chose ${item.selected_option}. ` : "Unanswered. ";
        feedback.textContent = `${chosenText}Correct answer: ${item.correct_option}`;
      }
    });

    const prefix = autoSubmitted ? "Time is up — quiz auto-submitted! " : "";
    resultBox.textContent = `${prefix}Score: ${result.correct}/${result.total} (${result.score_percent}%) — Skill level updated to ${result.awarded_level}/5 (Time taken: ${formatClock(elapsedSeconds)}).`;
    resultBox.classList.remove("hidden");
    if (submitBtn) submitBtn.textContent = "Completed";

    await loadDashboard();
    await loadAnalytics();
    showToast(`Quiz saved: ${result.score_percent}% (Level ${result.awarded_level}/5)`);
  } catch (err) {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "Submit Quiz";
    }
    showBanner(err.message);
  }
}

function launchSkillQuiz(skillId) {
  quizSkillSelect.value = String(skillId);
  document.querySelector('.tab-btn[data-tab="quiz"]').click();
  startSelectedQuiz();
}

gapTableBody.addEventListener("change", async (event) => {
  const select = event.target.closest(".skill-level-select");
  if (!select) return;
  try {
    await fetchJson(`/api/students/${studentSelect.value}/skills`, {
      method: "POST",
      body: JSON.stringify({
        skill_id: Number(select.dataset.skillId),
        current_level: Number(select.value),
      }),
    });
    await loadDashboard();
    await loadAnalytics();
    showToast(`Saved ${select.dataset.skillName} (${select.value}/5)`);
  } catch (err) {
    showBanner(err.message);
  }
});

document.getElementById("tab-dashboard").addEventListener("click", (event) => {
  const quizBtn = event.target.closest(".take-skill-quiz-btn");
  if (quizBtn) {
    launchSkillQuiz(quizBtn.dataset.skillId);
  }
});

recommendationsList.addEventListener("change", async (event) => {
  const select = event.target.closest(".plan-status-select");
  if (!select) return;
  const resourceId = Number(select.dataset.resourceId);
  try {
    await fetchJson(`/api/students/${studentSelect.value}/plan`, {
      method: "POST",
      body: JSON.stringify({
        resource_id: resourceId,
        status: select.value,
      }),
    });
    const rec = currentRecommendations.find((r) => Number(r.resource_id) === resourceId);
    if (rec) rec.status = select.value;
    renderRecommendations();
    showToast(`Marked "${rec ? rec.title : "resource"}" as ${select.value}`);
  } catch (err) {
    showBanner(err.message);
  }
});

roleComparisonList.addEventListener("click", (event) => {
  const card = event.target.closest(".comparison-item");
  if (!card) return;
  if (String(roleSelect.value) === String(card.dataset.roleId)) return;
  switchTargetRole(Number(card.dataset.roleId), card.dataset.roleName);
});

roleComparisonList.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" && event.key !== " ") return;
  const card = event.target.closest(".comparison-item");
  if (!card) return;
  event.preventDefault();
  if (String(roleSelect.value) === String(card.dataset.roleId)) return;
  switchTargetRole(Number(card.dataset.roleId), card.dataset.roleName);
});

document.querySelectorAll(".filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll(".filter-pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    currentPlanFilter = pill.dataset.filter;
    renderRecommendations();
  });
});

document.getElementById("quizContainer").addEventListener("change", (event) => {
  if (event.target.matches('input[type="radio"]') && quizTimerInterval !== null) {
    updateQuizTimerMeta("Timer active");
  }
});

studentSelect.addEventListener("change", () => {
  resetQuizView();
  loadDashboard().catch((err) => showBanner(err.message));
});

roleSelect.addEventListener("change", () => {
  const selectedText = roleSelect.value ? roleSelect.options[roleSelect.selectedIndex].text : "";
  switchTargetRole(roleSelect.value ? Number(roleSelect.value) : null, selectedText);
});

analyticsBranchFilter.addEventListener("change", () => {
  loadAnalytics().catch((err) => showBanner(err.message));
});

document.getElementById("toggleNewStudentBtn").addEventListener("click", () => {
  document.getElementById("newStudentForm").classList.toggle("hidden");
});

document.getElementById("createStudentBtn").addEventListener("click", async () => {
  const btn = document.getElementById("createStudentBtn");
  btn.disabled = true;
  try {
    hideBanner();
    const res = await fetchJson("/api/students", {
      method: "POST",
      body: JSON.stringify({
        full_name: document.getElementById("newName").value,
        email: document.getElementById("newEmail").value,
        branch: document.getElementById("newBranch").value,
        semester: document.getElementById("newSemester").value,
        target_role_id: Number(document.getElementById("newRole").value),
      }),
    });
    const students = await fetchJson("/api/students");
    renderStudentOptions(students);
    studentSelect.value = res.student_id;
    document.getElementById("newStudentForm").classList.add("hidden");
    document.getElementById("newName").value = "";
    document.getElementById("newEmail").value = "";
    document.getElementById("newBranch").value = "";
    document.getElementById("newSemester").value = "";
    await loadDashboard();
    await loadAnalytics();
    showToast("Student profile created");
  } catch (err) {
    showBanner(err.message);
  } finally {
    btn.disabled = false;
  }
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.add("hidden"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.remove("hidden");
  });
});

document.getElementById("loadQuizBtn").addEventListener("click", startSelectedQuiz);

document.getElementById("printReportBtn").addEventListener("click", () => {
  document.querySelector('.tab-btn[data-tab="dashboard"]').click();
  window.print();
});

document.getElementById("refreshBtn").addEventListener("click", async () => {
  await syncAll(true);
  showToast("Synced with MySQL database");
});

document.getElementById("deleteStudentBtn").addEventListener("click", async () => {
  const studentId = studentSelect.value;
  if (!studentId) return;
  const deleteBtn = document.getElementById("deleteStudentBtn");
  deleteBtn.disabled = true;

  try {
    hideBanner();
    await fetchJson(`/api/students/${studentId}`, { method: "DELETE" });
    resetQuizView();
    await syncAll(false);
    showToast("Student deleted");
  } catch (err) {
    showBanner(err.message);
  } finally {
    deleteBtn.disabled = false;
  }
});

// Automatically sync changes made directly in MySQL when switching back to this tab.
window.addEventListener("focus", () => syncAll(true));

syncAll(false);

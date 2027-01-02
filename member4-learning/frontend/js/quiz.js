/** Quiz, News-to-Quiz, Timer, Mistakes Review, and Opt-In Leaderboard (/quiz, /quiz/:topic). */

import { escapeHtml, formatISTDate, formatPercent, t } from "./formatters.js";

const TOPICS = [
  "interest_rates",
  "inflation",
  "banking",
  "personal_finance",
  "stock_market",
  "mutual_funds",
  "taxation",
  "retirement",
  "financial_safety",
  "ipo",
  "global_economy",
];

export async function renderQuizView(container, ctx, routeInfo) {
  const { apiBase, apiFetch, language, navigate, notify, dict, signal } = ctx;
  const routeTopic = routeInfo.param || "";
  const articleId = routeInfo.query.get("article_id");

  let activeQuiz = null;
  let selections = {};
  let submitResult = null;
  let idempotencyKey = "";
  let timerSecondsLeft = null;
  let timerHandle = null;
  let activeSubTab = "play";
  let historyList = [];
  let leaderboardList = [];
  let leaderboardOptIn = false;

  const stopTimer = () => {
    if (timerHandle) {
      clearInterval(timerHandle);
      timerHandle = null;
    }
  };
  ctx.registerCleanup(stopTimer);

  const startTimer = (seconds) => {
    stopTimer();
    if (!seconds) {
      timerSecondsLeft = null;
      return;
    }
    timerSecondsLeft = seconds;
    timerHandle = setInterval(() => {
      if (timerSecondsLeft <= 0) {
        stopTimer();
        return;
      }
      timerSecondsLeft -= 1;
      const el = container.querySelector("#sm-quiz-timer");
      if (el) el.textContent = `${Math.floor(timerSecondsLeft / 60)}:${String(timerSecondsLeft % 60).padStart(2, "0")}`;
    }, 1000);
  };

  const loadQuiz = async (loaderFn) => {
    stopTimer();
    submitResult = null;
    selections = {};
    idempotencyKey = `smq_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
    container.innerHTML = `<div class="sm-learn-skeleton"></div>`;
    try {
      activeQuiz = await loaderFn();
      if (activeQuiz?.fallback_quiz) {
        notify(activeQuiz.message || "Offering fallback topic quiz.", "info");
        activeQuiz = activeQuiz.fallback_quiz;
      }
      startTimer(activeQuiz?.time_limit_seconds || null);
      render();
    } catch (err) {
      container.innerHTML = `<div class="sm-learn-banner sm-learn-banner-error">${escapeHtml(err.message || "Unable to load quiz.")}</div>`;
    }
  };

  const loadDaily = () =>
    loadQuiz(async () => (await apiFetch(`${apiBase.learning}/quiz/daily?language=${language}`, { signal })).data);

  const loadTopic = (topic, quizType = "") =>
    loadQuiz(async () => {
      const q = new URLSearchParams({ language });
      if (quizType) q.set("quiz_type", quizType);
      return (await apiFetch(`${apiBase.learning}/quiz/topic/${topic}?${q.toString()}`, { signal })).data;
    });

  const loadNewsQuiz = (artId) =>
    loadQuiz(async () =>
      (
        await apiFetch(`${apiBase.learning}/quiz/news/${artId}?language=${language}`, {
          method: "POST",
          signal,
          body: JSON.stringify({ language, use_ai_wording: false }),
        })
      ).data
    );

  const loadHistory = async () => {
    try {
      const res = await apiFetch(`${apiBase.learning}/quiz/history`, { signal });
      historyList = res.data?.attempts || [];
    } catch {
      historyList = [];
    }
  };

  const loadLeaderboard = async () => {
    try {
      const [lbRes, scRes] = await Promise.all([
        apiFetch(`${apiBase.learning}/quiz/leaderboard`, { signal }),
        apiFetch(`${apiBase.learning}/score?language=${language}`, { signal }).catch(() => null),
      ]);
      leaderboardList = lbRes.data?.entries || [];
      leaderboardOptIn = Boolean(scRes?.data?.leaderboard_opt_in);
    } catch {
      leaderboardList = [];
    }
  };

  const render = () => {
    container.innerHTML = `
      <div class="sm-learn-header">
        <div>
          <h1 class="sm-learn-title">${escapeHtml(t(dict, "quiz.title"))}</h1>
          <p class="sm-learn-subtitle">${escapeHtml(t(dict, "quiz.subtitle"))}</p>
        </div>
        <button class="sm-learn-btn sm-learn-btn-primary sm-learn-btn-sm" id="sm-quiz-daily">${escapeHtml(t(dict, "quiz.daily_btn"))}</button>
      </div>

      <div class="sm-learn-subnav">
        <button class="sm-learn-tab ${activeSubTab === "play" ? "is-active" : ""}" data-qtab="play">Play Quiz</button>
        <button class="sm-learn-tab ${activeSubTab === "history" ? "is-active" : ""}" data-qtab="history">${escapeHtml(t(dict, "quiz.history"))}</button>
        <button class="sm-learn-tab ${activeSubTab === "leaderboard" ? "is-active" : ""}" data-qtab="leaderboard">${escapeHtml(t(dict, "quiz.leaderboard"))}</button>
      </div>

      ${
        activeSubTab === "history"
          ? renderHistory()
          : activeSubTab === "leaderboard"
          ? renderLeaderboard()
          : renderPlayArea()
      }
    `;
    wireEvents();
  };

  const renderPlayArea = () => `
    <div class="sm-learn-card" style="margin-bottom:16px;">
      <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
        <span style="font-size:13px;font-weight:600;">Topics & Modes:</span>
        ${TOPICS.map(
          (tp) => `<button class="sm-learn-btn ${activeQuiz?.topic_id === tp ? "sm-learn-btn-primary" : "sm-learn-btn-secondary"} sm-learn-btn-sm" data-qtopic="${tp}">${escapeHtml(tp.replace(/_/g, " "))}</button>`
        ).join("")}
      </div>
    </div>

    ${
      activeQuiz
        ? submitResult
          ? renderSubmitSummary()
          : renderQuestionsPlayer()
        : `<div class="sm-learn-card">Select a topic or click Daily Quiz to begin.</div>`
    }
  `;

  const renderQuestionsPlayer = () => {
    const answeredCount = Object.keys(selections).length;
    const total = activeQuiz.questions.length;
    const pct = total ? Math.round((answeredCount / total) * 100) : 0;
    return `
      <div class="sm-learn-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
          <div>
            <span class="sm-learn-badge">${escapeHtml(activeQuiz.quiz_type)}</span>
            <span class="sm-learn-badge sm-learn-badge-info">${escapeHtml(activeQuiz.topic_id)}</span>
            ${activeQuiz.is_demo ? `<span class="sm-learn-badge sm-learn-badge-warn">Sample Quiz</span>` : ""}
          </div>
          ${
            timerSecondsLeft !== null
              ? `<div class="sm-learn-badge sm-learn-badge-lime sm-learn-num">Timer: <span id="sm-quiz-timer">${Math.floor(timerSecondsLeft / 60)}:${String(timerSecondsLeft % 60).padStart(2, "0")}</span></div>`
              : ""
          }
        </div>
        <h2 style="font-size:20px;margin-bottom:8px;">${escapeHtml(activeQuiz.title)}</h2>
        <div class="sm-learn-progress-bar" style="margin-bottom:16px;">
          <div class="sm-learn-progress-fill" style="width:${pct}%"></div>
        </div>

        ${activeQuiz.questions
          .map(
            (q, idx) => `
          <div style="margin-bottom:18px;padding-bottom:14px;border-bottom:1px solid var(--sm-border);">
            <div style="font-weight:600;margin-bottom:10px;">Q${idx + 1}. ${escapeHtml(q.prompt)}</div>
            ${q.options
              .map(
                (opt) => `
              <label class="sm-learn-option ${selections[q.id] === opt.id ? "is-selected" : ""}" data-q-opt="${q.id}:${opt.id}">
                <input type="radio" name="sm-q-${q.id}" value="${opt.id}" ${selections[q.id] === opt.id ? "checked" : ""} />
                <span>${escapeHtml(opt.label)}</span>
              </label>`
              )
              .join("")}
          </div>`
          )
          .join("")}

        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
          <span style="font-size:13px;color:var(--sm-muted);">${answeredCount} of ${total} answered · IST Date: ${escapeHtml(activeQuiz.ist_date)}</span>
          <button class="sm-learn-btn sm-learn-btn-primary" id="sm-quiz-submit" ${answeredCount < total ? "disabled" : ""}>${escapeHtml(t(dict, "quiz.submit"))}</button>
        </div>
      </div>
    `;
  };

  const renderSubmitSummary = () => `
    <div class="sm-learn-card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
        <h2 style="font-size:21px;">${escapeHtml(t(dict, "quiz.score_banner"))}</h2>
        <span class="sm-learn-badge sm-learn-badge-lime">${submitResult.is_first_attempt ? "First Attempt (Scored)" : "Practice Attempt"}</span>
      </div>
      <div class="sm-learn-kpi-grid">
        <div class="sm-learn-kpi"><div class="sm-learn-kpi-label">Score</div><div class="sm-learn-kpi-value is-positive">${formatPercent(submitResult.score_percent)}</div></div>
        <div class="sm-learn-kpi"><div class="sm-learn-kpi-label">Correct Answers</div><div class="sm-learn-kpi-value">${submitResult.correct_count} / ${submitResult.total_questions}</div></div>
        <div class="sm-learn-kpi"><div class="sm-learn-kpi-label">XP Earned Now</div><div class="sm-learn-kpi-value">+${submitResult.xp_awarded_now} XP</div></div>
      </div>

      ${
        submitResult.article_id
          ? `<div class="sm-learn-banner" style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
              <span>Related Resources:</span>
              <button class="sm-learn-btn sm-learn-btn-secondary sm-learn-btn-sm" id="sm-q-open-article">Open Article #${submitResult.article_id}</button>
              <button class="sm-learn-btn sm-learn-btn-secondary sm-learn-btn-sm" id="sm-q-open-lesson">Open Lesson (${escapeHtml(submitResult.topic_id)})</button>
              <button class="sm-learn-btn sm-learn-btn-primary sm-learn-btn-sm" id="sm-q-open-emi">Try EMI Calculator (8.5% +0.25%)</button>
            </div>`
          : ""
      }

      <h3 style="margin:16px 0 10px;font-size:16px;">Answer Explanations</h3>
      ${submitResult.review
        .map(
          (item, i) => `
        <div class="sm-learn-banner ${item.is_correct ? "" : "sm-learn-banner-error"}" style="margin-bottom:10px;">
          <div><strong>Q${i + 1}: ${escapeHtml(item.prompt)}</strong></div>
          <div style="margin-top:4px;">Your answer: <strong>${escapeHtml(item.selected_label || "—")}</strong> · Correct answer: <strong>${escapeHtml(item.correct_label || "—")}</strong></div>
          <div style="margin-top:6px;">${escapeHtml(item.explanation)}</div>
        </div>`
        )
        .join("")}

      <div style="display:flex;gap:10px;margin-top:14px;">
        <button class="sm-learn-btn sm-learn-btn-secondary" id="sm-quiz-retry">Retry in Practice Mode</button>
        <button class="sm-learn-btn sm-learn-btn-primary" id="sm-quiz-view-score">View Knowledge Score</button>
      </div>
    </div>
  `;

  const renderHistory = () =>
    historyList.length
      ? `<div class="sm-learn-card"><div class="sm-learn-table-wrap"><table class="sm-learn-table">
          <thead><tr><th>Quiz</th><th>Topic</th><th>Type</th><th>Score</th><th>XP</th><th>Submitted (IST)</th></tr></thead>
          <tbody>${historyList
            .map(
              (h) => `<tr>
                <td>${escapeHtml(h.quiz_title)}</td>
                <td>${escapeHtml(h.topic_id)}</td>
                <td>${h.is_first_attempt ? "First Attempt" : "Practice"}</td>
                <td>${formatPercent(h.score_percent)} (${h.correct_count}/${h.total_questions})</td>
                <td>+${h.xp_awarded}</td>
                <td>${escapeHtml(formatISTDate(h.submitted_at_ist))}</td>
              </tr>`
            )
            .join("")}</tbody>
        </table></div></div>`
      : `<div class="sm-learn-card">No quiz attempts recorded yet.</div>`;

  const renderLeaderboard = () => `
    <div class="sm-learn-card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
        <div>
          <h3 style="font-size:17px;">Opt-In Literacy Leaderboard</h3>
          <p style="font-size:13px;color:var(--sm-muted);margin:4px 0 0;">Only learners who explicitly opt in appear here.</p>
        </div>
        <button class="sm-learn-btn sm-learn-btn-secondary sm-learn-btn-sm" id="sm-lb-toggle">${leaderboardOptIn ? "Opt Out of Leaderboard" : "Opt In to Leaderboard"}</button>
      </div>
      ${
        leaderboardList.length
          ? `<div class="sm-learn-table-wrap"><table class="sm-learn-table">
              <thead><tr><th>Rank</th><th>Learner</th><th>Total XP</th><th>IST Streak</th><th>Knowledge Score</th></tr></thead>
              <tbody>${leaderboardList
                .map(
                  (e) => `<tr>
                    <td>#${e.rank}</td>
                    <td>${escapeHtml(e.learner_label)} ${e.is_you ? "(You)" : ""}</td>
                    <td>${e.total_xp} XP</td>
                    <td>${e.current_streak} days</td>
                    <td>${e.overall_score}/100</td>
                  </tr>`
                )
                .join("")}</tbody>
            </table></div>`
          : `<p style="font-size:13px;color:var(--sm-muted);">No learners have opted into the leaderboard yet.</p>`
      }
    </div>
  `;

  const wireEvents = () => {
    container.querySelector("#sm-quiz-daily")?.addEventListener("click", () => {
      activeSubTab = "play";
      loadDaily();
    });
    container.querySelectorAll("[data-qtab]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        activeSubTab = btn.dataset.qtab;
        if (activeSubTab === "history") await loadHistory();
        if (activeSubTab === "leaderboard") await loadLeaderboard();
        render();
      });
    });
    container.querySelectorAll("[data-qtopic]").forEach((btn) => {
      btn.addEventListener("click", () => loadTopic(btn.dataset.qtopic));
    });
    container.querySelectorAll("[data-q-opt]").forEach((el) => {
      el.addEventListener("click", () => {
        const [qid, oid] = el.dataset.qOpt.split(":").map(Number);
        selections[qid] = oid;
        render();
      });
    });
    container.querySelector("#sm-quiz-submit")?.addEventListener("click", async () => {
      stopTimer();
      try {
        const answers = Object.entries(selections).map(([qid, oid]) => ({
          question_id: Number(qid),
          selected_option_id: Number(oid),
        }));
        const res = await apiFetch(`${apiBase.learning}/quiz/submit?language=${language}`, {
          method: "POST",
          signal,
          body: JSON.stringify({
            quiz_id: activeQuiz.id,
            idempotency_key: idempotencyKey,
            is_practice: false,
            answers,
          }),
        });
        submitResult = res.data;
        notify(`Quiz submitted! Score: ${submitResult.score_percent}%`, "success");
        render();
      } catch (err) {
        notify(err.message || "Sign in required to submit quiz.", "error");
      }
    });
    container.querySelector("#sm-quiz-retry")?.addEventListener("click", () => {
      submitResult = null;
      selections = {};
      idempotencyKey = `smq_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
      startTimer(activeQuiz?.time_limit_seconds || null);
      render();
    });
    container.querySelector("#sm-quiz-view-score")?.addEventListener("click", () => navigate("/knowledge-score"));
    container.querySelector("#sm-q-open-article")?.addEventListener("click", () => navigate(`/news/${submitResult.article_id}`));
    container.querySelector("#sm-q-open-lesson")?.addEventListener("click", () => navigate(`/learn/${submitResult.topic_id}`));
    container.querySelector("#sm-q-open-emi")?.addEventListener("click", () => navigate("/calculators/emi?rate=8.5&change=0.25"));
    container.querySelector("#sm-lb-toggle")?.addEventListener("click", async () => {
      try {
        await apiFetch(`${apiBase.learning}/quiz/leaderboard/preference`, {
          method: "POST",
          signal,
          body: JSON.stringify({ opt_in: !leaderboardOptIn }),
        });
        await loadLeaderboard();
        render();
      } catch (err) {
        notify(err.message || "Sign in required.", "error");
      }
    });
  };

  if (articleId) {
    await loadNewsQuiz(articleId);
  } else if (routeTopic) {
    await loadTopic(routeTopic);
  } else {
    await loadDaily();
  }
}

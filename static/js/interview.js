/**
 * PrepGo Live Interview Room controller.
 * - Zero full-page reloads using fetch()
 * - ElevenLabs MP3 playback with graceful window.speechSynthesis fallback
 * - Browser Web Speech API (Speech-to-Text) with text-box fallback
 */
(function () {
  const root = document.getElementById("interview-app");
  if (!root) return;

  const sessionId = root.dataset.sessionId;
  const totalQuestions = parseInt(root.dataset.totalQuestions, 10) || 5;
  let activeLanguage = root.dataset.language || "en";
  let activeLanguageLabel = root.dataset.languageLabel || "English";
  let activeSpeechLocale = root.dataset.speechLocale || "en-IN";

  const stage = document.getElementById("voice-stage");
  const stateLabel = document.getElementById("voice-state-label");
  const stateIcon = document.getElementById("orb-icon");
  const ttsBadge = document.getElementById("tts-provider-badge");
  const localeCodeEl = document.getElementById("session-locale-code");

  const questionCard = document.getElementById("question-card");
  const questionCounter = document.getElementById("question-counter");
  const questionTextEl = document.getElementById("question-text");
  const progressBar = document.getElementById("interview-progress-bar");
  const progressText = document.getElementById("interview-progress-text");

  const replayBtn = document.getElementById("replay-audio-btn");
  const stopAudioBtn = document.getElementById("stop-audio-btn");
  const micBtn = document.getElementById("mic-toggle-btn");
  const micStatus = document.getElementById("mic-status");
  const answerInput = document.getElementById("answer-input");
  const submitBtn = document.getElementById("submit-answer-btn");
  const clearBtn = document.getElementById("clear-answer-btn");
  const roomFeedback = document.getElementById("room-feedback");
  const evalPanel = document.getElementById("latest-evaluation");
  const evalScore = document.getElementById("eval-score");
  const evalFeedbackText = document.getElementById("eval-feedback");
  const evalOrder = document.getElementById("eval-question-order");
  const sttSupportNote = document.getElementById("stt-support-note");
  const historyList = document.getElementById("session-history-list");

  let currentQuestionText = questionTextEl?.textContent.trim() || "";
  let currentAudioPayload = null;
  let activeAudioEl = null;
  let recognition = null;
  let isListening = false;
  let isSubmitting = false;

  // Set animated stage state: ready | speaking | listening | evaluating
  function setVoiceState(state, message) {
    if (stage) stage.setAttribute("data-state", state);
    if (stateLabel) stateLabel.textContent = message;
    if (stateIcon) {
      const iconMap = {
        ready: "bi-soundwave",
        speaking: "bi-volume-up-fill",
        listening: "bi-mic-fill",
        evaluating: "bi-hourglass-split",
      };
      stateIcon.className = `bi ${iconMap[state] || "bi-soundwave"}`;
    }
  }

  function showBanner(msg, type = "danger") {
    if (!roomFeedback) return;
    roomFeedback.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show py-2 px-3 small mb-3" role="alert">
      ${escapeHtml(msg)}
      <button type="button" class="btn-close btn-sm" data-bs-dismiss="alert" aria-label="Close"></button>
    </div>`;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str || "";
    return div.innerHTML;
  }

  function stopAllAudio() {
    if (activeAudioEl) {
      activeAudioEl.pause();
      activeAudioEl = null;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (!isListening && !isSubmitting) {
      setVoiceState("ready", "Ready for your answer");
    }
  }

  function applyLocale(locale, languageCode, languageLabel) {
    if (locale) activeSpeechLocale = locale;
    if (languageCode) activeLanguage = languageCode;
    if (languageLabel) activeLanguageLabel = languageLabel;
    if (localeCodeEl) localeCodeEl.textContent = activeSpeechLocale;
    if (recognition) {
      recognition.lang = activeSpeechLocale;
    }
  }

  function pickVoiceForLocale(locale) {
    const voices = window.speechSynthesis.getVoices() || [];
    if (!voices.length) return null;
    const normalized = (locale || "en-IN").toLowerCase();
    const langPrefix = normalized.split("-")[0];

    // 1. Exact locale match (preferring natural/Google/Microsoft voices)
    return (
      voices.find(
        (v) =>
          v.lang.toLowerCase() === normalized &&
          /natural|google|lekha|neel|swara|heera|aria|rishi/i.test(v.name)
      ) ||
      voices.find((v) => v.lang.toLowerCase() === normalized) ||
      // 2. Same language prefix (e.g., hi-* or en-*)
      voices.find((v) => v.lang.toLowerCase().startsWith(langPrefix + "-")) ||
      voices.find((v) => v.lang.toLowerCase() === langPrefix) ||
      // 3. Fallback to any English voice for Latin-script Hinglish/English
      (langPrefix !== "hi" ? voices.find((v) => /^en/i.test(v.lang)) : null) ||
      null
    );
  }

  function speakWithBrowser(text, localeOverride) {
    if (!("speechSynthesis" in window) || !text) {
      setVoiceState("ready", "Ready (read question above)");
      return;
    }
    const locale = localeOverride || activeSpeechLocale || "en-IN";
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = locale;
    utterance.rate = activeLanguage === "hi" ? 0.94 : 0.98;
    utterance.pitch = 1.0;

    const preferred = pickVoiceForLocale(locale);
    if (preferred) utterance.voice = preferred;

    utterance.onstart = () =>
      setVoiceState("speaking", `AI interviewer is speaking (${activeLanguageLabel})...`);
    utterance.onend = () => {
      if (!isListening && !isSubmitting) {
        setVoiceState("ready", "Your turn — speak or type your answer");
      }
    };
    utterance.onerror = () => {
      if (!isListening && !isSubmitting) {
        setVoiceState("ready", "Ready for your answer");
      }
    };

    if (ttsBadge) {
      ttsBadge.textContent = `Browser Voice (${locale})`;
    }
    window.speechSynthesis.speak(utterance);
  }

  function playQuestionAudio(text, audioPayload) {
    stopAllAudio();
    currentQuestionText = text;
    currentAudioPayload = audioPayload || null;

    if (audioPayload) {
      applyLocale(
        audioPayload.speech_locale,
        audioPayload.language,
        audioPayload.language_label
      );
    }

    if (audioPayload && !audioPayload.fallback && audioPayload.audio_base64) {
      try {
        const mime = audioPayload.content_type || "audio/mpeg";
        activeAudioEl = new Audio(`data:${mime};base64,${audioPayload.audio_base64}`);
        activeAudioEl.onplay = () =>
          setVoiceState("speaking", `AI interviewer is speaking (${activeLanguageLabel} · ElevenLabs)...`);
        activeAudioEl.onended = () => {
          if (!isListening && !isSubmitting) {
            setVoiceState("ready", "Your turn — speak or type your answer");
          }
        };
        activeAudioEl.onerror = () => speakWithBrowser(text, audioPayload.speech_locale);
        if (ttsBadge) {
          ttsBadge.textContent = `ElevenLabs (${activeLanguageLabel})`;
        }
        const playPromise = activeAudioEl.play();
        if (playPromise && typeof playPromise.catch === "function") {
          playPromise.catch(() => {
            // Autoplay blocked before user gesture — leave ready for replay button
            setVoiceState("ready", "Click 'Speak Question' to listen");
          });
        }
        return;
      } catch (_) {
        // Fallback smoothly
      }
    }

    speakWithBrowser(text, audioPayload?.speech_locale);
  }

  // Ensure async browser voice lists are warmed up for hi-IN / en-IN selection
  if ("speechSynthesis" in window && typeof window.speechSynthesis.onvoiceschanged !== "undefined") {
    window.speechSynthesis.onvoiceschanged = () => {
      window.speechSynthesis.getVoices();
    };
  }

  // Initialize Speech-to-Text (Web Speech API)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition && micBtn) {
    recognition = new SpeechRecognition();
    recognition.lang = activeSpeechLocale;
    recognition.continuous = true;
    recognition.interimResults = true;

    let finalTranscript = "";

    recognition.onstart = () => {
      isListening = true;
      stopAllAudio();
      micBtn.classList.add("is-listening");
      micBtn.innerHTML = `<i class="bi bi-stop-circle-fill me-2"></i>Stop Recording`;
      if (micStatus) {
        micStatus.textContent = `Listening (${activeSpeechLocale})... speak clearly into your microphone.`;
      }
      setVoiceState("listening", `Listening (${activeLanguageLabel})...`);
    };

    recognition.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += chunk + " ";
        } else {
          interim += chunk;
        }
      }
      if (answerInput) {
        answerInput.value = (finalTranscript + interim).trim();
      }
    };

    recognition.onerror = (event) => {
      if (event.error !== "no-speech" && event.error !== "aborted") {
        showBanner(`Microphone notice: ${event.error}. You can type your answer below.`, "warning");
      }
    };

    recognition.onend = () => {
      isListening = false;
      micBtn.classList.remove("is-listening");
      micBtn.innerHTML = `<i class="bi bi-mic-fill me-2"></i>Start Speaking`;
      if (micStatus) micStatus.textContent = "Click mic to speak, or edit the text box directly.";
      if (!isSubmitting) {
        setVoiceState("ready", "Ready — review or submit your answer");
      }
    };

    micBtn.addEventListener("click", () => {
      if (isListening) {
        recognition.stop();
      } else {
        finalTranscript = answerInput?.value.trim() ? answerInput.value.trim() + " " : "";
        try {
          recognition.start();
        } catch (_) {
          // Already started
        }
      }
    });
  } else if (micBtn) {
    micBtn.disabled = true;
    micBtn.innerHTML = `<i class="bi bi-mic-mute me-2"></i>Mic Unavailable`;
    if (sttSupportNote) {
      sttSupportNote.classList.remove("d-none");
    }
  }

  replayBtn?.addEventListener("click", () => {
    playQuestionAudio(currentQuestionText, currentAudioPayload);
  });

  stopAudioBtn?.addEventListener("click", stopAllAudio);

  clearBtn?.addEventListener("click", () => {
    if (answerInput) {
      answerInput.value = "";
      answerInput.focus();
    }
  });

  function updateProgress(order, percent) {
    if (questionCounter) questionCounter.textContent = `Question ${order} of ${totalQuestions}`;
    if (progressBar) {
      progressBar.style.width = `${percent}%`;
      progressBar.setAttribute("aria-valuenow", String(percent));
    }
    if (progressText) progressText.textContent = `${percent}% complete`;
  }

  function appendEvaluationCard(evalData) {
    if (!evalData) return;
    if (evalPanel && evalScore && evalFeedbackText && evalOrder) {
      evalOrder.textContent = `Q${evalData.question_order}`;
      evalScore.textContent = `${evalData.score}/10`;
      evalScore.className = "pg-score-pill " + (
        evalData.score >= 7.5 ? "pg-score-high" :
        evalData.score >= 5.0 ? "pg-score-mid" : "pg-score-low"
      );
      evalFeedbackText.textContent = evalData.feedback;
      evalPanel.classList.remove("d-none");
    }

    if (historyList) {
      const placeholder = document.getElementById("empty-history-item");
      if (placeholder) placeholder.remove();
      const li = document.createElement("div");
      li.className = "d-flex justify-content-between align-items-center py-2 border-bottom small";
      li.innerHTML = `
        <span class="text-truncate me-2">Question ${evalData.question_order}</span>
        <span class="badge rounded-pill ${
          evalData.score >= 7.5 ? "bg-success-subtle text-success" :
          evalData.score >= 5.0 ? "bg-primary-subtle text-primary" : "bg-danger-subtle text-danger"
        }">${evalData.score}/10</span>
      `;
      historyList.appendChild(li);
    }
  }

  async function submitAnswer() {
    if (isSubmitting) return;
    if (isListening && recognition) {
      recognition.stop();
    }
    stopAllAudio();

    const answer = (answerInput?.value || "").trim();
    if (!answer) {
      showBanner("Please speak or type your answer before submitting.", "warning");
      answerInput?.focus();
      return;
    }

    isSubmitting = true;
    const origBtn = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Evaluating...`;
    roomFeedback.innerHTML = "";
    setVoiceState("evaluating", "Analyzing your answer...");

    try {
      const data = await window.PrepGo.fetchJSON(`/api/sessions/${sessionId}/answer/`, {
        method: "POST",
        body: JSON.stringify({ answer }),
      });

      appendEvaluationCard(data.evaluation);

      if (data.status === "completed") {
        updateProgress(totalQuestions, 100);
        if (questionCard) {
          questionCard.innerHTML = `
            <div class="text-center py-3">
              <div class="pg-icon-pill mx-auto mb-3 bg-success-subtle text-success">
                <i class="bi bi-check-circle-fill"></i>
              </div>
              <h4 class="fw-bold mb-2">Interview Complete!</h4>
              <p class="text-muted mb-3">Overall Score: <strong>${data.overall_score}/10</strong>. Redirecting to your detailed feedback report...</p>
              <a href="${data.report_url}" class="btn btn-primary">
                View Feedback Report <i class="bi bi-arrow-right ms-1"></i>
              </a>
            </div>
          `;
        }
        setVoiceState("ready", "Session complete!");
        setTimeout(() => {
          window.location.href = data.report_url;
        }, 1200);
        return;
      }

      // Smooth transition to next question with zero full-page reload
      applyLocale(data.speech_locale, data.language, data.language_label);
      const nextQ = data.current_question;
      questionCard?.classList.add("is-updating");
      setTimeout(() => {
        if (questionTextEl) questionTextEl.textContent = nextQ.question_text;
        if (answerInput) answerInput.value = "";
        updateProgress(data.progress.current, data.progress.percent);
        questionCard?.classList.remove("is-updating");
        playQuestionAudio(nextQ.question_text, data.audio);
      }, 220);

      submitBtn.disabled = false;
      submitBtn.innerHTML = origBtn;
      isSubmitting = false;
    } catch (err) {
      showBanner(err.message, "danger");
      submitBtn.disabled = false;
      submitBtn.innerHTML = origBtn;
      isSubmitting = false;
      setVoiceState("ready", "Ready — try submitting again");
    }
  }

  submitBtn?.addEventListener("click", submitAnswer);

  // Ctrl/Cmd + Enter shortcut
  answerInput?.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      submitAnswer();
    }
  });

  // Initial load: fetch active question & TTS audio payload
  async function loadCurrentQuestion() {
    try {
      const data = await window.PrepGo.fetchJSON(`/api/sessions/${sessionId}/current/`);
      if (data.status === "completed") {
        window.location.href = data.report_url;
        return;
      }
      applyLocale(data.speech_locale, data.language, data.language_label);
      if (data.current_question) {
        if (questionTextEl) questionTextEl.textContent = data.current_question.question_text;
        updateProgress(data.progress.current, data.progress.percent);
        playQuestionAudio(data.current_question.question_text, data.audio);
      }
    } catch (err) {
      showBanner("Could not fetch audio automatically. Click 'Speak Question' to listen.", "warning");
    }
  }

  loadCurrentQuestion();
})();

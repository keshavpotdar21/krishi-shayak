let activeAudio = null;

export function stopActiveAudio() {
  if (activeAudio) {
    try {
      activeAudio.pause();
      activeAudio.currentTime = 0;
    } catch {
      void 0;
    }
    activeAudio = null;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      void 0;
    }
  }
}

export function playBase64Wav(audioBase64) {
  if (!audioBase64) return false;
  try {
    stopActiveAudio();
    const audio = new Audio(`data:audio/wav;base64,${audioBase64}`);
    activeAudio = audio;
    audio.play().catch(() => {});
    return true;
  } catch {
    return false;
  }
}

export async function speakText(text, lang = "kn", audioBase64 = "") {
  if (!text) return;
  if (audioBase64 && playBase64Wav(audioBase64)) {
    return;
  }
  try {
    const res = await fetch("/api/channel/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang })
    });
    if (res.ok) {
      const data = await res.json();
      if (data.audio_base64 && playBase64Wav(data.audio_base64)) {
        return;
      }
    }
  } catch {
    void 0;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    try {
      stopActiveAudio();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = lang === "kn" ? "kn-IN" : "en-IN";
      utter.rate = 0.95;
      const voices = window.speechSynthesis.getVoices();
      const match = voices.find((v) => v.lang.toLowerCase().startsWith(lang === "kn" ? "kn" : "en"));
      if (match) {
        utter.voice = match;
      }
      window.speechSynthesis.speak(utter);
    } catch {
      void 0;
    }
  }
}

export function supportsSpeechRecognition() {
  return typeof window !== "undefined" && ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);
}

export function startSpeechRecognition(lang = "kn", onInterim, onComplete, onError, options = {}) {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Rec) {
    if (onError) onError("Speech recognition unavailable in this browser");
    return null;
  }

  const manualOnly = options.manualOnly !== undefined ? Boolean(options.manualOnly) : true;
  const silenceMs = options.silenceMs || 3200;
  const releaseTailMs = options.releaseTailMs || 450;

  let active = true;
  let releasing = false;
  let accumulatedFinal = "";
  let latestCombined = "";
  let silenceTimer = null;
  let releaseTimer = null;
  let recognition = null;

  const clearTimers = () => {
    if (silenceTimer) {
      clearTimeout(silenceTimer);
      silenceTimer = null;
    }
    if (releaseTimer) {
      clearTimeout(releaseTimer);
      releaseTimer = null;
    }
  };

  const emitFinal = () => {
    if (!active && !releasing) return;
    active = false;
    releasing = false;
    clearTimers();
    try {
      recognition?.stop();
    } catch {
      void 0;
    }
    const text = (latestCombined || accumulatedFinal).trim();
    if (onComplete) onComplete(text);
  };

  const finishOnRelease = () => {
    if (!active || releasing) return;
    releasing = true;
    active = false;
    clearTimers();
    try {
      recognition?.stop();
    } catch {
      void 0;
    }
    releaseTimer = setTimeout(() => {
      releasing = false;
      const text = (latestCombined || accumulatedFinal).trim();
      if (onComplete) onComplete(text);
    }, releaseTailMs);
  };

  const scheduleSilenceFinish = () => {
    if (manualOnly) return;
    if (silenceTimer) clearTimeout(silenceTimer);
    if ((latestCombined || accumulatedFinal).trim()) {
      silenceTimer = setTimeout(emitFinal, silenceMs);
    }
  };

  const mountRecognition = () => {
    if (!active) return;
    recognition = new Rec();
    recognition.lang = lang === "kn" ? "kn-IN" : "en-IN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 3;

    let sessionFinal = "";

    recognition.onresult = (event) => {
      let interim = "";
      let finals = "";
      for (let i = 0; i < event.results.length; i++) {
        const res = event.results[i];
        let piece = res[0]?.transcript || "";
        if (lang === "kn" && res.length > 1) {
          for (let altIdx = 0; altIdx < res.length; altIdx++) {
            const altText = res[altIdx]?.transcript || "";
            if (/[\u0c80-\u0cff]/.test(altText)) {
              piece = altText;
              break;
            }
          }
        }
        if (res.isFinal) {
          finals += (finals ? " " : "") + piece.trim();
        } else {
          interim += (interim ? " " : "") + piece.trim();
        }
      }
      sessionFinal = finals;
      latestCombined = [accumulatedFinal, sessionFinal, interim].filter(Boolean).join(" ").trim();
      if (onInterim) onInterim(latestCombined);
      scheduleSilenceFinish();
    };

    recognition.onerror = (event) => {
      if ((event.error === "no-speech" || event.error === "aborted") && active) {
        return;
      }
      active = false;
      releasing = false;
      clearTimers();
      if (onError) onError(event.error || "Mic error");
    };

    recognition.onend = () => {
      if (sessionFinal) {
        accumulatedFinal = [accumulatedFinal, sessionFinal].filter(Boolean).join(" ").trim();
        latestCombined = accumulatedFinal;
        sessionFinal = "";
      }
      if (releasing) {
        clearTimers();
        releasing = false;
        const text = (latestCombined || accumulatedFinal).trim();
        if (onComplete) onComplete(text);
        return;
      }
      if (active) {
        try {
          mountRecognition();
        } catch {
          emitFinal();
        }
      }
    };

    try {
      recognition.start();
    } catch {
      active = false;
      clearTimers();
      if (onError) onError("Unable to start microphone");
    }
  };

  mountRecognition();

  return {
    stop: finishOnRelease,
    cancel: () => {
      active = false;
      releasing = false;
      clearTimers();
      try {
        recognition?.abort();
      } catch {
        void 0;
      }
    }
  };
}

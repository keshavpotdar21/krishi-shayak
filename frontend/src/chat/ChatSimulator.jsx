import React, { useEffect, useRef, useState } from "react";
import {
  LogIn,
  MapPin,
  Mic,
  MicOff,
  PanelRight,
  Phone,
  RefreshCw,
  Send,
  ShieldAlert,
  Upload,
  UserPlus,
  Volume2,
  VolumeX
} from "lucide-react";
import { api } from "../api.js";
import { playBase64Wav, speakText, startSpeechRecognition, stopActiveAudio, supportsSpeechRecognition } from "../voice.js";

const SAMPLE_PHONES = [
  { label: "FRUITS: Basavaraju (9000000001)", phone: "9000000001" },
  { label: "FRUITS: Lakshmi + Enterprise (9000000002)", phone: "9000000002" },
  { label: "FRUITS: Ramesh No-Bank (9000000003)", phone: "9000000003" }
];

const CROP_OPTIONS = [
  { id: "paddy", labelEn: "Paddy", labelKn: "ಭತ್ತ" },
  { id: "ragi", labelEn: "Ragi", labelKn: "ರಾಗಿ" },
  { id: "maize", labelEn: "Maize", labelKn: "ಮೆಕ್ಕೆಜೋಳ" },
  { id: "groundnut", labelEn: "Groundnut", labelKn: "ಶೇಂಗಾ" },
  { id: "tur", labelEn: "Tur Dal", labelKn: "ತೊಗರಿ" },
  { id: "cotton", labelEn: "Cotton", labelKn: "ಹತ್ತಿ" }
];

const STATUS_STYLE = {
  eligible: "bg-emerald-100 text-emerald-800 border-emerald-300",
  maybe: "bg-amber-100 text-amber-800 border-amber-300",
  near_miss: "bg-orange-100 text-orange-800 border-orange-300",
  not_eligible: "bg-stone-200 text-stone-700 border-stone-300"
};

export default function ChatSimulator() {
  const [phone, setPhone] = useState("9888887777");
  const [customPhone, setCustomPhone] = useState("9888887777");
  const [showAuthModal, setShowAuthModal] = useState(true);
  const [authMode, setAuthMode] = useState("register");
  const [formState, setFormState] = useState({
    phone: "9888887777",
    language: "kn",
    name: "",
    taluk: "Mandya",
    village: "Kiragavalu",
    land_acres: "2.0",
    crops: ["paddy", "ragi"],
    irrigation: "rainfed",
    has_bank_account: true,
    has_enterprise: false,
    age: "38",
    consent: true
  });
  const [authError, setAuthError] = useState("");

  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [lang, setLang] = useState("kn");
  const [voiceOn, setVoiceOn] = useState(true);
  const [speechLang, setSpeechLang] = useState("kn");
  const [listening, setListening] = useState(false);
  const [micNote, setMicNote] = useState("");
  const [showInspector, setShowInspector] = useState(true);
  const [inspectorData, setInspectorData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [extraPanel, setExtraPanel] = useState(null);
  const endRef = useRef(null);
  const fileRef = useRef(null);
  const recRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const refreshInspector = async (targetPhone) => {
    try {
      const data = await api.getFarmerByPhone(targetPhone);
      setInspectorData(data);
      if (data.farmer?.language) setLang(data.farmer.language);
    } catch {
      setInspectorData(null);
    }
  };

  const startConversation = async (targetPhone) => {
    setMessages([]);
    setLoading(true);
    try {
      const res = await api.sendMessage({ phone: targetPhone, text: "hi", include_audio: true });
      setLang(res.language || "kn");
      setMessages([{ id: Date.now(), sender: "bot", ...res }]);
      if (voiceOn) speakText(res.text, res.language, res.audio_base64);
      await refreshInspector(targetPhone);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    startConversation(phone);
  }, [phone]);

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setLoading(true);
    try {
      const res = await api.registerFarmer({
        ...formState,
        land_acres: parseFloat(formState.land_acres) || 1.0,
        age: parseInt(formState.age, 10) || 35
      });
      setPhone(formState.phone);
      setCustomPhone(formState.phone);
      setLang(res.language);
      setShowAuthModal(false);
      setMessages([{ id: Date.now(), sender: "bot", ...res }]);
      if (voiceOn) speakText(res.text, res.language, res.audio_base64);
      await refreshInspector(formState.phone);
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setLoading(true);
    try {
      const res = await api.loginFarmer(customPhone, formState.language);
      setPhone(customPhone);
      setLang(res.language);
      setShowAuthModal(false);
      setMessages([{ id: Date.now(), sender: "bot", ...res }]);
      if (voiceOn) speakText(res.text, res.language, res.audio_base64);
      await refreshInspector(customPhone);
    } catch (err) {
      setAuthError(err.message);
      setAuthMode("register");
      setFormState((prev) => ({ ...prev, phone: customPhone }));
    } finally {
      setLoading(false);
    }
  };

  const toggleCrop = (cropId) => {
    setFormState((prev) => {
      const exists = prev.crops.includes(cropId);
      const next = exists ? prev.crops.filter((c) => c !== cropId) : [...prev.crops, cropId];
      return { ...prev, crops: next.length ? next : [cropId] };
    });
  };

  const sendText = async (textToSend, coords = null) => {
    const trimmed = (textToSend || "").trim();
    if (!trimmed && !coords) return;
    const userMsg = {
      id: Date.now(),
      sender: "user",
      text: coords ? `📍 Location (${coords.lat.toFixed(3)}, ${coords.lon.toFixed(3)})` : trimmed
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.sendMessage({
        phone,
        text: trimmed,
        lat: coords?.lat,
        lon: coords?.lon,
        include_audio: true
      });
      setLang(res.language || lang);
      setMessages((prev) => [...prev, { id: Date.now() + 1, sender: "bot", ...res }]);
      if (voiceOn) speakText(res.text, res.language, res.audio_base64);
      await refreshInspector(phone);
    } catch (err) {
      setMessages((prev) => [...prev, { id: Date.now() + 1, sender: "bot", text: err.message }]);
    } finally {
      setLoading(false);
    }
  };

  const sendVoiceQuery = async (transcriptHint, hintLang, uploadedFile = null) => {
    setMessages((prev) => [
      ...prev,
      { id: Date.now(), sender: "user", text: `🎤 ${transcriptHint || uploadedFile?.name || "Voice note"}` }
    ]);
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("phone", phone);
      fd.append("lang_hint", hintLang || lang);
      if (transcriptHint) fd.append("transcript_hint", transcriptHint);
      if (uploadedFile) fd.append("file", uploadedFile);
      const res = await api.sendAudioNote(fd);
      setLang(res.language || lang);
      setMessages((prev) => [...prev, { id: Date.now() + 1, sender: "bot", ...res }]);
      if (voiceOn) speakText(res.text, res.language, res.audio_base64);
      await refreshInspector(phone);
    } catch (err) {
      setMessages((prev) => [...prev, { id: Date.now() + 1, sender: "bot", text: err.message }]);
    } finally {
      setLoading(false);
    }
  };

  const holdStartRef = useRef(0);
  const holdingRef = useRef(false);

  const startHoldMic = (e) => {
    e.preventDefault();
    if (holdingRef.current) return;
    setMicNote("");
    stopActiveAudio();
    if (!supportsSpeechRecognition()) {
      setMicNote(
        speechLang === "kn"
          ? "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ನೇರ ಮೈಕ್ ಲಭ್ಯವಿಲ್ಲ; ಮಾದರಿ ಕನ್ನಡ ಧ್ವನಿ ಪ್ರಶ್ನೆ ಕಳುಹಿಸಲಾಗಿದೆ."
          : "Live mic unavailable in this browser; sending sample voice query."
      );
      sendVoiceQuery(
        speechLang === "kn" ? "ಪಿಎಂ ಕಿಸಾನ್ ಯೋಜನೆಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?" : "What documents are needed for PM-KISAN?",
        speechLang
      );
      return;
    }
    holdingRef.current = true;
    holdStartRef.current = Date.now();
    try {
      e.currentTarget.setPointerCapture(e.pointerId);
    } catch {
      void 0;
    }
    setListening(true);
    setMicNote(
      speechLang === "kn"
        ? "🔴 ಕೇಳಿಸಿಕೊಳ್ಳುತ್ತಿದ್ದೇನೆ (ಕನ್ನಡ kn-IN)... ಬಟನ್ ಹಿಡಿದುಕೊಂಡು ಪೂರ್ತಿ ಮಾತನಾಡಿ, ಮುಗಿದ ನಂತರ ಬಿಡಿ"
        : "🔴 Listening (English en-IN)... hold button while speaking, release when done"
    );
    recRef.current = startSpeechRecognition(
      speechLang,
      (liveText) => {
        setInput(liveText);
      },
      (finalTranscript) => {
        holdingRef.current = false;
        setListening(false);
        setMicNote("");
        setInput("");
        if (finalTranscript) {
          sendVoiceQuery(finalTranscript, speechLang);
        } else {
          setMicNote(
            speechLang === "kn"
              ? "ಮಾತನಾಡುವಾಗ ಮೈಕ್ ಬಟನ್ ಅನ್ನು ಒತ್ತಿ ಹಿಡಿದುಕೊಳ್ಳಿ, ಮುಗಿದ ನಂತರ ಬಿಡಿ."
              : "Hold the mic button while speaking, and release after you finish."
          );
        }
      },
      (errCode) => {
        holdingRef.current = false;
        setListening(false);
        setMicNote(
          speechLang === "kn"
            ? `ಮೈಕ್ ದೋಷ (${errCode}). ದಯವಿಟ್ಟು Chrome/Edge ನಲ್ಲಿ ಮೈಕ್ ಅನುಮತಿ ನೀಡಿ ಅಥವಾ 🎤 ಕನ್ನಡ ಬಟನ್ ಬಳಸಿ.`
            : `Mic error (${errCode}). Allow microphone permission or use quick voice buttons.`
        );
      },
      { manualOnly: true, releaseTailMs: 450 }
    );
  };

  const releaseHoldMic = (e) => {
    if (!holdingRef.current) return;
    holdingRef.current = false;
    try {
      if (e?.pointerId !== undefined && e.currentTarget.hasPointerCapture(e.pointerId)) {
        e.currentTarget.releasePointerCapture(e.pointerId);
      }
    } catch {
      void 0;
    }
    const heldMs = Date.now() - holdStartRef.current;
    if (heldMs < 250) {
      recRef.current?.cancel();
      setListening(false);
      setInput("");
      setMicNote(
        speechLang === "kn"
          ? "ಮಾತನಾಡುವಾಗ ಮೈಕ್ ಬಟನ್ ಅನ್ನು ಒತ್ತಿ ಹಿಡಿದುಕೊಳ್ಳಿ, ಮುಗಿದ ನಂತರ ಬಿಡಿ."
          : "Hold the mic button while speaking, and release when done."
      );
      return;
    }
    setMicNote(speechLang === "kn" ? "ಪ್ರಕ್ರಿಯೆಗೊಳಿಸಲಾಗುತ್ತಿದೆ..." : "Processing your voice...");
    recRef.current?.stop();
  };

  const handleExtra = async (type) => {
    const taluk = inspectorData?.profile?.taluk || "Mandya";
    if (type === "weather") {
      const w = await api.getWeather(taluk, lang);
      setExtraPanel({ title: lang === "kn" ? "ಹವಾಮಾನ ಮಾಹಿತಿ" : "Weather Alert", content: w.message });
    } else if (type === "prices") {
      const p = await api.getPrices();
      setExtraPanel({
        title: lang === "kn" ? "ಮಾರುಕಟ್ಟೆ ಬೆಲೆ" : "Mandi Prices",
        content: p.prices.map((r) => `${r.crop.toUpperCase()} (${r.market}): ₹${r.modal_price}/${r.unit}`).join("\n")
      });
    } else if (type === "harvest") {
      const crop = inspectorData?.profile?.crops?.[0] || "paddy";
      const h = await api.getHarvest(crop, lang);
      setExtraPanel({
        title: `${lang === "kn" ? "ಕಟಾವು ಯೋಜನೆ" : "Harvest Planner"} (${h.crop})`,
        content: h.stages.map((s) => `${s.estimated_date} — ${s.stage}`).join("\n")
      });
    }
  };

  const updateAppStatus = async (schemeId, status) => {
    if (!inspectorData?.farmer?.id) return;
    await api.updateApplication(inspectorData.farmer.id, schemeId, status);
    await refreshInspector(phone);
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-2xl border border-stone-200 p-3 shadow-sm flex flex-wrap gap-2 items-center justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => {
              setAuthMode("register");
              setShowAuthModal((s) => !s);
            }}
            className="bg-emerald-700 hover:bg-emerald-800 text-white px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5"
          >
            <UserPlus className="w-3.5 h-3.5" />
            {lang === "kn" ? "ರೈತ ನೋಂದಣಿ / ಸ್ವಂತ ವಿವರ ಸೇರಿಸಿ" : "Farmer Register / Add Details"}
          </button>
          <button
            onClick={() => {
              setAuthMode("login");
              setShowAuthModal((s) => !s);
            }}
            className="bg-amber-100 hover:bg-amber-200 text-amber-950 border border-amber-300 px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5"
          >
            <LogIn className="w-3.5 h-3.5" />
            {lang === "kn" ? "ಲಾಗಿನ್ (ಫೋನ್ ಸಂಖ್ಯೆ)" : "Farmer Login"}
          </button>
          <div className="flex items-center gap-1.5 text-xs">
            <Phone className="w-3.5 h-3.5 text-emerald-700" />
            <select
              value={SAMPLE_PHONES.some((p) => p.phone === phone) ? phone : ""}
              onChange={(e) => {
                if (e.target.value) {
                  setPhone(e.target.value);
                  setCustomPhone(e.target.value);
                  setShowAuthModal(false);
                }
              }}
              className="text-xs border border-stone-300 rounded-lg px-2 py-1 bg-stone-50"
            >
              <option value="">{`Active: ${phone}`}</option>
              {SAMPLE_PHONES.map((p) => (
                <option key={p.phone} value={p.phone}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => {
              const next = !voiceOn;
              if (!next) stopActiveAudio();
              setVoiceOn(next);
            }}
            className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1 border ${
              voiceOn ? "bg-emerald-50 text-emerald-800 border-emerald-200" : "bg-stone-100 text-stone-600 border-stone-200"
            }`}
          >
            {voiceOn ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
            {voiceOn ? (lang === "kn" ? "ಧ್ವನಿ ಆನ್" : "Voice On") : "Muted"}
          </button>
          <button
            onClick={() => setShowInspector((s) => !s)}
            className="px-2.5 py-1.5 rounded-lg text-xs font-medium border border-stone-200 bg-stone-50 hover:bg-stone-100 flex items-center gap-1"
          >
            <PanelRight className="w-3.5 h-3.5" />
            {lang === "kn" ? "ವಿವರ ಮತ್ತು ಯೋಜನೆಗಳು" : "Profile & Schemes"}
          </button>
        </div>
      </div>

      {showAuthModal && (
        <div className="bg-white rounded-2xl border-2 border-emerald-600 p-5 shadow-md space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex gap-2">
              <button
                onClick={() => setAuthMode("register")}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold ${
                  authMode === "register" ? "bg-emerald-700 text-white" : "bg-stone-100 text-stone-700"
                }`}
              >
                {formState.language === "kn" ? "ಹೊಸ ರೈತ ವಿವರ ಸೇರಿಸಿ" : "New Farmer / Add Details"}
              </button>
              <button
                onClick={() => setAuthMode("login")}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold ${
                  authMode === "login" ? "bg-emerald-700 text-white" : "bg-stone-100 text-stone-700"
                }`}
              >
                {formState.language === "kn" ? "ಈಗಾಗಲೇ ನೋಂದಾಯಿಸಿದ ಲಾಗಿನ್" : "Existing Farmer Login"}
              </button>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span>Language / ಭಾಷೆ:</span>
              <button
                type="button"
                onClick={() => setFormState((p) => ({ ...p, language: "kn" }))}
                className={`px-2.5 py-1 rounded-md font-bold ${
                  formState.language === "kn" ? "bg-amber-400 text-emerald-950" : "bg-stone-100"
                }`}
              >
                ಕನ್ನಡ
              </button>
              <button
                type="button"
                onClick={() => setFormState((p) => ({ ...p, language: "en" }))}
                className={`px-2.5 py-1 rounded-md font-bold ${
                  formState.language === "en" ? "bg-amber-400 text-emerald-950" : "bg-stone-100"
                }`}
              >
                English
              </button>
              <button onClick={() => setShowAuthModal(false)} className="text-stone-400 hover:text-stone-700 font-bold px-2">
                ✕
              </button>
            </div>
          </div>

          {authMode === "login" ? (
            <form onSubmit={handleLoginSubmit} className="flex flex-wrap gap-3 items-end text-xs">
              <div className="flex-1 min-w-[200px] space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ (10 ಅಂಕಿ)" : "Mobile Number (10 digits)"}
                </label>
                <input
                  required
                  value={customPhone}
                  onChange={(e) => setCustomPhone(e.target.value)}
                  placeholder="9888887777"
                  className="w-full border border-stone-300 rounded-xl px-3 py-2 text-sm"
                />
              </div>
              <button type="submit" disabled={loading} className="bg-emerald-700 hover:bg-emerald-800 text-white px-5 py-2.5 rounded-xl font-bold text-xs">
                {formState.language === "kn" ? "ಲಾಗಿನ್ ಮಾಡಿ ಮತ್ತು ಯೋಜನೆ ನೋಡಿ" : "Login & View Schemes"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegisterSubmit} className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              <div className="space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ *" : "Phone Number *"}
                </label>
                <input
                  required
                  value={formState.phone}
                  onChange={(e) => setFormState({ ...formState, phone: e.target.value })}
                  placeholder="9845012345"
                  className="w-full border border-stone-300 rounded-xl px-3 py-2"
                />
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ರೈತರ ಹೆಸರು *" : "Farmer Name *"}
                </label>
                <input
                  required
                  value={formState.name}
                  onChange={(e) => setFormState({ ...formState, name: e.target.value })}
                  placeholder={formState.language === "kn" ? "ಉದಾ: ಮಂಜುನಾಥ್" : "e.g. Manjunath"}
                  className="w-full border border-stone-300 rounded-xl px-3 py-2"
                />
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ತಾಲೂಕು" : "Taluk"}
                </label>
                <select
                  value={formState.taluk}
                  onChange={(e) => setFormState({ ...formState, taluk: e.target.value })}
                  className="w-full border border-stone-300 rounded-xl px-3 py-2"
                >
                  <option value="Mandya">Mandya (ಮಂಡ್ಯ)</option>
                  <option value="Hassan">Hassan (ಹಾಸನ)</option>
                  <option value="Tumakuru">Tumakuru (ತುಮಕೂರು)</option>
                </select>
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ಗ್ರಾಮ" : "Village"}
                </label>
                <input
                  required
                  value={formState.village}
                  onChange={(e) => setFormState({ ...formState, village: e.target.value })}
                  className="w-full border border-stone-300 rounded-xl px-3 py-2"
                />
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ಭೂಮಿ (ಎಕರೆ)" : "Land (Acres)"}
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  value={formState.land_acres}
                  onChange={(e) => setFormState({ ...formState, land_acres: e.target.value })}
                  className="w-full border border-stone-300 rounded-xl px-3 py-2"
                />
              </div>
              <div className="space-y-1">
                <label className="font-semibold text-stone-700">
                  {formState.language === "kn" ? "ನೀರಾವರಿ" : "Irrigation"}
                </label>
                <select
                  value={formState.irrigation}
                  onChange={(e) => setFormState({ ...formState, irrigation: e.target.value })}
                  className="w-full border border-stone-300 rounded-xl px-3 py-2"
                >
                  <option value="rainfed">{formState.language === "kn" ? "ಮಳೆಯಾಶ್ರಿತ (Rainfed)" : "Rainfed"}</option>
                  <option value="irrigated">{formState.language === "kn" ? "ನೀರಾವರಿ (Irrigated)" : "Irrigated"}</option>
                </select>
              </div>

              <div className="md:col-span-3 space-y-1">
                <label className="font-semibold text-stone-700 block">
                  {formState.language === "kn" ? "ಬೆಳೆಗಳನ್ನು ಆಯ್ಕೆಮಾಡಿ" : "Select Crops"}
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {CROP_OPTIONS.map((crop) => {
                    const active = formState.crops.includes(crop.id);
                    return (
                      <button
                        type="button"
                        key={crop.id}
                        onClick={() => toggleCrop(crop.id)}
                        className={`px-3 py-1 rounded-full border font-semibold ${
                          active ? "bg-emerald-700 text-white border-emerald-700" : "bg-stone-50 text-stone-700 border-stone-300"
                        }`}
                      >
                        {formState.language === "kn" ? `${crop.labelKn} (${crop.labelEn})` : crop.labelEn}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="md:col-span-3 flex flex-wrap gap-4 items-center pt-1">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={formState.has_bank_account}
                    onChange={(e) => setFormState({ ...formState, has_bank_account: e.target.checked })}
                  />
                  <span>{formState.language === "kn" ? "ಬ್ಯಾಂಕ್ ಖಾತೆ ಇದೆ" : "Has Bank Account"}</span>
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={formState.has_enterprise}
                    onChange={(e) => setFormState({ ...formState, has_enterprise: e.target.checked })}
                  />
                  <span>{formState.language === "kn" ? "ಆಹಾರ ಸಂಸ್ಕರಣಾ ಘಟಕ (PMFME)" : "Micro Food Enterprise"}</span>
                </label>
                <label className="flex items-center gap-1.5 font-semibold text-emerald-900">
                  <input
                    type="checkbox"
                    required
                    checked={formState.consent}
                    onChange={(e) => setFormState({ ...formState, consent: e.target.checked })}
                  />
                  <span>
                    {formState.language === "kn"
                      ? "ಯೋಜನೆಗಳ ಅರ್ಹತೆ ಪರಿಶೀಲನೆಗೆ ನನ್ನ ಒಪ್ಪಿಗೆ ಇದೆ"
                      : "I consent to use my farm details for scheme matching"}
                  </span>
                </label>
              </div>

              <div className="md:col-span-3 flex items-center justify-between pt-1">
                <span className="text-[11px] text-amber-800">
                  {formState.language === "kn"
                    ? "ಸುರಕ್ಷತೆ: ಆಧಾರ್, ಬ್ಯಾಂಕ್ ಸಂಖ್ಯೆ ಅಥವಾ ಒಟಿಪಿ ಕೇಳುವುದಿಲ್ಲ."
                    : "Safety: We never ask for Aadhaar, bank account numbers, or application OTPs."}
                </span>
                <button
                  type="submit"
                  disabled={loading}
                  className="bg-emerald-700 hover:bg-emerald-800 text-white px-5 py-2.5 rounded-xl font-bold"
                >
                  {formState.language === "kn" ? "ಉಳಿಸಿ, ಲಾಗಿನ್ ಮಾಡಿ ಮತ್ತು ಯೋಜನೆ ನೋಡಿ" : "Save, Login & Get My Schemes"}
                </button>
              </div>
            </form>
          )}
          {authError && <div className="text-xs text-rose-600 font-medium">{authError}</div>}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className={showInspector ? "lg:col-span-7 flex flex-col items-center" : "lg:col-span-12 flex flex-col items-center"}>
          <div className="w-full max-w-md bg-[#efeae2] rounded-3xl shadow-xl border-4 border-stone-800 overflow-hidden flex flex-col h-[640px]">
            <div className="bg-[#075e54] text-white px-4 py-3 flex items-center justify-between">
              <div>
                <div className="font-bold text-sm">ಕೃಷಿ ಸಹಾಯಕ • Krishi Sahayak</div>
                <div className="text-[11px] text-emerald-100">
                  {inspectorData?.profile?.name ? `${inspectorData.profile.name} (${phone})` : phone} • {lang === "kn" ? "ಕನ್ನಡ" : "English"}
                </div>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => sendText(lang === "kn" ? "English" : "ಕನ್ನಡ")}
                  className="text-[11px] bg-white/15 hover:bg-white/25 px-2.5 py-1 rounded-md font-semibold"
                >
                  {lang === "kn" ? "Switch to English" : "ಕನ್ನಡಕ್ಕೆ ಬದಲಿಸಿ"}
                </button>
                <button
                  onClick={() => startConversation(phone)}
                  title="Restart Chat"
                  className="p-1.5 rounded-md hover:bg-white/15"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            <div className="bg-amber-50 border-b border-amber-200 px-3 py-1.5 text-[11px] text-amber-900 flex items-center gap-1.5">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0 text-amber-700" />
              <span>
                {lang === "kn"
                  ? "ಎಚ್ಚರಿಕೆ: ಆಧಾರ್, ಬ್ಯಾಂಕ್ ಸಂಖ್ಯೆ ಅಥವಾ ಒಟಿಪಿ ಎಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ."
                  : "Never share Aadhaar, bank numbers, or OTPs for scheme applications."}
              </span>
            </div>

            <div className="flex-1 overflow-y-auto p-3 space-y-3">
              {messages.map((m) => (
                <div key={m.id} className={`flex flex-col ${m.sender === "user" ? "items-end" : "items-start"}`}>
                  <div
                    className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm shadow-sm whitespace-pre-line ${
                      m.sender === "user"
                        ? "bg-[#d9fdd3] text-stone-900 rounded-tr-sm"
                        : "bg-white text-stone-900 rounded-tl-sm"
                    }`}
                  >
                    <div>{m.text}</div>
                    {m.citations?.length > 0 && (
                      <div className="mt-1.5 text-[10px] text-emerald-700 font-semibold">
                        Source: {m.citations.join(", ")} (conf: {m.confidence})
                      </div>
                    )}
                    {m.sender === "bot" && (
                      <button
                        onClick={() => speakText(m.text, m.language || lang, m.audio_base64)}
                        className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-emerald-700 hover:text-emerald-900 font-semibold"
                      >
                        <Volume2 className="w-3.5 h-3.5" /> {lang === "kn" ? "ಧ್ವನಿ ಕೇಳಿ" : "Play voice"}
                      </button>
                    )}
                  </div>

                  {m.matches?.length > 0 && (
                    <div className="w-full space-y-2 mt-2">
                      {m.matches.map((sc) => (
                        <div key={sc.scheme_id} className="bg-white rounded-xl p-3 border border-stone-200 shadow-sm text-xs space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-stone-900">
                              {lang === "kn" ? sc.name_kn || sc.scheme_id.toUpperCase() : sc.name_en || sc.scheme_id.toUpperCase()}
                            </span>
                            <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold uppercase ${STATUS_STYLE[sc.status] || ""}`}>
                              {sc.status === "near_miss" ? (lang === "kn" ? "1 ಹೆಜ್ಜೆ ದೂರ" : "One Step Away") : sc.status.replace("_", " ")}
                            </span>
                          </div>
                          <p className="text-stone-700">{sc.explanation}</p>
                          {sc.one_step_away && (
                            <div className="bg-orange-50 text-orange-800 px-2 py-1 rounded border border-orange-200">
                              {lang === "kn" ? "ಒಂದು ಹೆಜ್ಜೆ ದೂರ:" : "One step away:"} {sc.one_step_away}
                            </div>
                          )}
                          {sc.documents?.length > 0 && (
                            <div className="text-stone-600">
                              <span className="font-semibold">{lang === "kn" ? "ದಾಖಲೆಗಳು:" : "Docs:"}</span> {sc.documents.join(", ")}
                            </div>
                          )}
                          {sc.bundles?.length > 0 && (
                            <div className="text-emerald-700">
                              <span className="font-semibold">{lang === "kn" ? "ಇತರ ಯೋಜನೆಗಳು:" : "Also check:"}</span> {sc.bundles.join(", ")}
                            </div>
                          )}
                          {sc.verify && (
                            <div className="text-[10px] text-amber-700 italic">
                              {lang === "kn" ? "ಮಾದರಿ ನಿಯಮ — ಅಧಿಕೃತ ಜಾಲತಾಣದಲ್ಲಿ ದೃಢೀಕರಿಸಿ" : "Illustrative rule — confirm with official source"}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {m.buttons?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-2 max-w-[92%]">
                      {m.buttons.map((btn) => (
                        <button
                          key={btn}
                          onClick={() => sendText(btn)}
                          className="bg-white hover:bg-emerald-50 text-emerald-800 border border-emerald-300 font-medium text-xs px-3 py-1.5 rounded-full shadow-xs transition"
                        >
                          {btn}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {loading && <div className="text-xs text-stone-500 italic">{lang === "kn" ? "ಪ್ರಕ್ರಿಯೆಗೊಳಿಸಲಾಗುತ್ತಿದೆ..." : "Typing..."}</div>}
              <div ref={endRef} />
            </div>

            {micNote && (
              <div className="bg-amber-100 text-amber-950 px-3 py-1 text-[11px] font-medium border-t border-amber-200">
                {micNote}
              </div>
            )}

            <div className="bg-stone-100 px-2.5 py-1.5 border-t border-stone-200 flex flex-wrap gap-1">
              <button
                onClick={() => sendVoiceQuery("ಪಿಎಂ ಕಿಸಾನ್ ಯೋಜನೆಗೆ ಯಾವ ದಾಖಲೆಗಳು ಬೇಕು?", "kn")}
                className="text-[10px] bg-emerald-100 hover:bg-emerald-200 text-emerald-900 px-2 py-1 rounded-md font-medium"
              >
                🎤 ಕನ್ನಡ: ಪಿಎಂ-ಕಿಸಾನ್
              </button>
              <button
                onClick={() => sendVoiceQuery("ಕೃಷಿ ಭಾಗ್ಯ ಹೊಂಡ ಯೋಜನೆ ಮಾಹಿತಿ ನೀಡಿ", "kn")}
                className="text-[10px] bg-emerald-100 hover:bg-emerald-200 text-emerald-900 px-2 py-1 rounded-md font-medium"
              >
                🎤 ಕನ್ನಡ: ಕೃಷಿ ಭಾಗ್ಯ
              </button>
              <button
                onClick={() => sendVoiceQuery("How do I apply for crop insurance PMFBY?", "en")}
                className="text-[10px] bg-sky-100 hover:bg-sky-200 text-sky-900 px-2 py-1 rounded-md font-medium"
              >
                🎤 EN: PMFBY
              </button>
              <button
                onClick={() => setSpeechLang((s) => (s === "kn" ? "en" : "kn"))}
                className="text-[10px] bg-amber-100 hover:bg-amber-200 text-amber-950 border border-amber-300 px-2 py-1 rounded-md font-bold"
              >
                {speechLang === "kn" ? "🎙️ Mic: ಕನ್ನಡ (kn-IN)" : "🎙️ Mic: English (en-IN)"}
              </button>
              <button onClick={() => handleExtra("weather")} className="text-[10px] bg-white border border-stone-300 px-2 py-1 rounded-md">
                {lang === "kn" ? "ಹವಾಮಾನ" : "Weather"}
              </button>
              <button onClick={() => handleExtra("prices")} className="text-[10px] bg-white border border-stone-300 px-2 py-1 rounded-md">
                {lang === "kn" ? "ಬೆಲೆ" : "Prices"}
              </button>
              <button onClick={() => handleExtra("harvest")} className="text-[10px] bg-white border border-stone-300 px-2 py-1 rounded-md">
                {lang === "kn" ? "ಕಟಾವು" : "Harvest"}
              </button>
            </div>

            <div className="bg-[#f0f2f5] p-2.5 flex items-center gap-1.5 border-t border-stone-200">
              <button
                onClick={() => sendText("", { lat: 12.5218, lon: 76.8951 })}
                title="Share Mandya Location Pin"
                className="p-2 rounded-full bg-white border border-stone-300 text-stone-700 hover:bg-stone-50"
              >
                <MapPin className="w-4 h-4 text-rose-600" />
              </button>
              <button
                onClick={() => fileRef.current?.click()}
                title="Upload Audio Note"
                className="p-2 rounded-full bg-white border border-stone-300 text-stone-700 hover:bg-stone-50"
              >
                <Upload className="w-4 h-4 text-stone-700" />
              </button>
              <input
                ref={fileRef}
                type="file"
                accept="audio/*"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) sendVoiceQuery("", speechLang, f);
                }}
              />
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendText(input)}
                placeholder={lang === "kn" ? "ಕನ್ನಡದಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ ಅಥವಾ ಮೈಕ್ ಹಿಡಿದು ಮಾತನಾಡಿ..." : "Type or hold mic to speak..."}
                className="flex-1 bg-white rounded-full px-3.5 py-2 text-sm border border-stone-300 focus:outline-none focus:border-emerald-600"
              />
              <button
                type="button"
                onPointerDown={startHoldMic}
                onPointerUp={releaseHoldMic}
                onPointerCancel={releaseHoldMic}
                onContextMenu={(e) => e.preventDefault()}
                title={speechLang === "kn" ? "ಮಾತನಾಡುವಾಗ ಹಿಡಿದಿಟ್ಟುಕೊಳ್ಳಿ, ಮುಗಿದ ನಂತರ ಬಿಡಿ" : "Hold to speak, release when done"}
                className={`px-3 py-2.5 rounded-full text-white flex items-center gap-1 text-xs font-bold touch-none select-none transition ${
                  listening ? "bg-rose-600 scale-105 ring-4 ring-rose-300 animate-pulse" : "bg-amber-600 hover:bg-amber-700"
                }`}
              >
                {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                <span>{listening ? (speechLang === "kn" ? "ಬಿಡಿ" : "Release") : (speechLang === "kn" ? "ಹಿಡಿಯಿರಿ" : "Hold")}</span>
              </button>
              <button
                onClick={() => sendText(input)}
                className="p-2.5 rounded-full bg-[#00a884] hover:bg-[#008f70] text-white"
              >
                <Send className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        {showInspector && (
          <div className="lg:col-span-5 space-y-4">
            {extraPanel && (
              <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 shadow-sm">
                <div className="flex justify-between items-center mb-1">
                  <h3 className="font-bold text-sm text-emerald-900">{extraPanel.title}</h3>
                  <button onClick={() => setExtraPanel(null)} className="text-xs text-emerald-700">Close</button>
                </div>
                <pre className="text-xs whitespace-pre-wrap font-sans text-emerald-950">{extraPanel.content}</pre>
              </div>
            )}

            <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-sm text-stone-900">
                  {lang === "kn" ? "ರೈತ ಪ್ರೊಫೈಲ್ ಮತ್ತು ಅರ್ಹ ಯೋಜನೆಗಳು" : "Farmer Profile & Matched Schemes"}
                </h3>
                <span className="text-[11px] bg-stone-100 px-2 py-0.5 rounded font-mono">
                  State: {inspectorData?.farmer?.dialogue_state || "LANGUAGE"}
                </span>
              </div>

              {inspectorData ? (
                <>
                  <div className="grid grid-cols-2 gap-2 text-xs bg-stone-50 p-3 rounded-xl border border-stone-200">
                    <div><span className="text-stone-500">Name:</span> {inspectorData.profile.name || "-"}</div>
                    <div><span className="text-stone-500">Source:</span> <span className="font-semibold">{inspectorData.profile.source}</span></div>
                    <div><span className="text-stone-500">Taluk:</span> {inspectorData.profile.taluk || "-"}</div>
                    <div><span className="text-stone-500">Land:</span> {inspectorData.profile.land_acres ?? "-"} ac</div>
                    <div><span className="text-stone-500">Crops:</span> {(inspectorData.profile.crops || []).join(", ") || "-"}</div>
                    <div><span className="text-stone-500">Irrigation:</span> {inspectorData.profile.irrigation || "-"}</div>
                    <div><span className="text-stone-500">Consent:</span> {inspectorData.farmer.consent_at ? "Granted" : "Pending"}</div>
                    <div><span className="text-stone-500">Status:</span> {inspectorData.farmer.status}</div>
                  </div>

                  <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
                    {inspectorData.matches.map((m) => (
                      <div key={m.scheme_id} className="border border-stone-200 rounded-xl p-2.5 text-xs space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold">{lang === "kn" ? m.name_kn : m.name_en}</span>
                          <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold ${STATUS_STYLE[m.status] || ""}`}>
                            {m.status}
                          </span>
                        </div>
                        <div className="text-stone-700">{m.explanation}</div>
                        <div className="text-emerald-700">Met: {m.reasons_met.join("; ") || "None"}</div>
                        {m.reasons_failed.length > 0 && (
                          <div className="text-rose-700">Missing/Failed: {m.reasons_failed.join("; ")}</div>
                        )}
                        <div className="flex items-center justify-between pt-1">
                          <span className="text-[11px] text-stone-500">Application status:</span>
                          <select
                            value={m.application_status || "not_started"}
                            onChange={(e) => updateAppStatus(m.scheme_id, e.target.value)}
                            className="text-[11px] border border-stone-300 rounded px-1.5 py-0.5"
                          >
                            <option value="not_started">not_started</option>
                            <option value="in_progress">in_progress</option>
                            <option value="submitted">submitted</option>
                            <option value="approved">approved</option>
                            <option value="rejected">rejected</option>
                          </select>
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className="text-xs text-stone-500">
                  {lang === "kn"
                    ? "ಮೇಲಿನ ಫಾರ್ಮ್‌ನಲ್ಲಿ ನಿಮ್ಮ ವಿವರಗಳನ್ನು ಸೇರಿಸಿ ಅಥವಾ ಚಾಟ್ ಮೂಲಕ ನೋಂದಾಯಿಸಿ."
                    : "Fill out the Farmer Register form above or register in the chat to view matched schemes."}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

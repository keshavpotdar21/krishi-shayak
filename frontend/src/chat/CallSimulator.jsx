import React, { useState } from "react";
import { Mic, PhoneCall, PhoneOff, Volume2 } from "lucide-react";
import { api } from "../api.js";
import { playBase64Wav, speakText, startSpeechRecognition, supportsSpeechRecognition } from "../voice.js";

export default function CallSimulator() {
  const [phone, setPhone] = useState("9000000001");
  const [lang, setLang] = useState("kn");
  const [direction, setDirection] = useState("inbound");
  const [session, setSession] = useState(null);
  const [dtmfInput, setDtmfInput] = useState("");
  const [error, setError] = useState("");

  const startCall = async () => {
    setError("");
    try {
      const res = await api.startCall(direction, phone, lang);
      setSession(res);
      speakText(res.reply, res.language, res.audio_base64);
    } catch (err) {
      setError(err.message);
    }
  };

  const sendInput = async (val) => {
    if (!session) return;
    try {
      const res = await api.stepCall(session.session_id, val);
      setSession(res);
      setDtmfInput("");
      speakText(res.reply, res.language, res.audio_base64);
    } catch (err) {
      setError(err.message);
    }
  };

  const voiceAnswer = () => {
    if (!supportsSpeechRecognition()) {
      sendInput("1");
      return;
    }
    startSpeechRecognition(
      session?.language || lang,
      (live) => setDtmfInput(live),
      (finalText) => {
        if (finalText) sendInput(finalText);
      }
    );
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-12 gap-6 max-w-4xl mx-auto">
      <div className="md:col-span-5 bg-stone-900 text-white rounded-3xl p-6 shadow-xl space-y-4">
        <div className="text-center space-y-1">
          <div className="text-xs uppercase tracking-wider text-emerald-400 font-semibold">Toll-Free 1800-KRISHI</div>
          <h2 className="text-lg font-bold">AI Voice Call Simulator</h2>
        </div>

        <div className="space-y-2 text-xs">
          <label className="block text-stone-400">Caller Number</label>
          <input
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            className="w-full bg-stone-800 border border-stone-700 rounded-xl px-3 py-2 text-white text-sm"
          />
          <div className="flex gap-2">
            <select
              value={direction}
              onChange={(e) => setDirection(e.target.value)}
              className="flex-1 bg-stone-800 border border-stone-700 rounded-xl px-2 py-2 text-xs"
            >
              <option value="inbound">Inbound Call</option>
              <option value="outbound">Outbound AI Call</option>
            </select>
            <select
              value={lang}
              onChange={(e) => setLang(e.target.value)}
              className="flex-1 bg-stone-800 border border-stone-700 rounded-xl px-2 py-2 text-xs"
            >
              <option value="kn">ಕನ್ನಡ</option>
              <option value="en">English</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2 pt-2">
          {["1", "2", "3", "1234", "9", "STOP"].map((key) => (
            <button
              key={key}
              disabled={!session || session.state === "ENDED"}
              onClick={() => sendInput(key)}
              className="bg-stone-800 hover:bg-stone-700 disabled:opacity-40 py-3 rounded-xl font-bold text-sm"
            >
              {key}
            </button>
          ))}
        </div>

        <div className="flex gap-2 pt-2">
          <button
            onClick={startCall}
            className="flex-1 bg-emerald-600 hover:bg-emerald-500 py-3 rounded-xl font-bold text-sm flex items-center justify-center gap-2"
          >
            <PhoneCall className="w-4 h-4" /> Start Call
          </button>
          {session && session.state !== "ENDED" && (
            <button
              onClick={() => sendInput("3")}
              className="bg-rose-600 hover:bg-rose-500 px-4 py-3 rounded-xl font-bold text-sm flex items-center justify-center"
            >
              <PhoneOff className="w-4 h-4" />
            </button>
          )}
        </div>
        {error && <div className="text-xs text-rose-400">{error}</div>}
      </div>

      <div className="md:col-span-7 bg-white rounded-2xl border border-stone-200 p-5 shadow-sm flex flex-col h-[500px]">
        <div className="flex items-center justify-between pb-3 border-b border-stone-200">
          <div>
            <h3 className="font-bold text-sm">Live Call Transcript</h3>
            <div className="text-xs text-stone-500">
              State: {session?.state || "IDLE"} | Real calls flag: {String(session?.real_calls_enabled ?? false)}
            </div>
          </div>
          {session?.audio_base64 && (
            <button
              onClick={() => {
                playBase64Wav(session.audio_base64);
                speakText(session.reply, session.language, session.audio_base64);
              }}
              className="text-xs bg-emerald-50 text-emerald-800 border border-emerald-200 px-3 py-1.5 rounded-lg flex items-center gap-1"
            >
              <Volume2 className="w-3.5 h-3.5" /> Replay AI Voice
            </button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto py-4 space-y-3">
          {!session && (
            <div className="text-sm text-stone-500">
              Press Start Call. The AI greets you, sends simulated OTP 1234, reads your top eligible schemes, and lets you press 1 for details or 2 for an officer.
            </div>
          )}
          {session?.transcript?.map((turn, idx) => (
            <div
              key={idx}
              className={`p-3 rounded-xl text-sm ${
                turn.speaker === "ai" ? "bg-emerald-50 text-emerald-950 border border-emerald-200" : "bg-stone-100 text-stone-900 ml-8"
              }`}
            >
              <div className="text-[10px] font-bold uppercase text-stone-500 mb-0.5">{turn.speaker}</div>
              <div>{turn.text}</div>
            </div>
          ))}
        </div>

        <div className="flex gap-2 pt-3 border-t border-stone-200">
          <input
            value={dtmfInput}
            onChange={(e) => setDtmfInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendInput(dtmfInput)}
            placeholder="Type DTMF or spoken reply (e.g. 1, 1234, 2)..."
            disabled={!session || session.state === "ENDED"}
            className="flex-1 border border-stone-300 rounded-xl px-3 py-2 text-sm"
          />
          <button
            disabled={!session || session.state === "ENDED"}
            onClick={voiceAnswer}
            className="bg-amber-600 hover:bg-amber-700 disabled:opacity-40 text-white px-3 py-2 rounded-xl"
          >
            <Mic className="w-4 h-4" />
          </button>
          <button
            disabled={!session || session.state === "ENDED"}
            onClick={() => sendInput(dtmfInput)}
            className="bg-emerald-700 hover:bg-emerald-800 disabled:opacity-40 text-white px-4 py-2 rounded-xl text-sm font-medium"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}

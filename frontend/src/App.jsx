import React, { useState } from "react";
import { LayoutDashboard, MessageSquare, PhoneCall, Sprout } from "lucide-react";
import CallSimulator from "./chat/CallSimulator.jsx";
import ChatSimulator from "./chat/ChatSimulator.jsx";
import OfficerDashboard from "./officer/OfficerDashboard.jsx";

export default function App() {
  const [view, setView] = useState("chat");

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-emerald-900 text-white shadow-md">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="bg-amber-400 text-emerald-950 p-2 rounded-xl">
              <Sprout className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-base leading-tight">ಕೃಷಿ ಸಹಾಯಕ • Krishi Sahayak</h1>
              <p className="text-[11px] text-emerald-200">
                Karnataka Farmer Scheme Matching, Voice AI & Officer Outreach Platform
              </p>
            </div>
          </div>

          <nav className="flex gap-1.5 bg-emerald-950/60 p-1 rounded-xl">
            <button
              onClick={() => setView("chat")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                view === "chat" ? "bg-amber-400 text-emerald-950" : "text-emerald-100 hover:bg-emerald-800"
              }`}
            >
              <MessageSquare className="w-3.5 h-3.5" /> WhatsApp Simulator
            </button>
            <button
              onClick={() => setView("call")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                view === "call" ? "bg-amber-400 text-emerald-950" : "text-emerald-100 hover:bg-emerald-800"
              }`}
            >
              <PhoneCall className="w-3.5 h-3.5" /> Toll-Free AI Call
            </button>
            <button
              onClick={() => setView("officer")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                view === "officer" ? "bg-amber-400 text-emerald-950" : "text-emerald-100 hover:bg-emerald-800"
              }`}
            >
              <LayoutDashboard className="w-3.5 h-3.5" /> Officer Dashboard
            </button>
          </nav>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">
        {view === "chat" && <ChatSimulator />}
        {view === "call" && <CallSimulator />}
        {view === "officer" && <OfficerDashboard />}
      </main>
    </div>
  );
}

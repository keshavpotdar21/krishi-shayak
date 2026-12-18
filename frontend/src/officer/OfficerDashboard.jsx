import React, { useEffect, useState } from "react";
import {
  BarChart3,
  BellRing,
  Brain,
  CheckCircle2,
  FileText,
  Film,
  Inbox,
  ShieldCheck,
  XCircle
} from "lucide-react";
import { api } from "../api.js";

const TABS = [
  { id: "coverage", label: "Coverage", icon: BarChart3 },
  { id: "approvals", label: "Approvals & Video", icon: Film },
  { id: "broadcast", label: "Broadcast & Fallback", icon: BellRing },
  { id: "inbox", label: "Escalation Inbox", icon: Inbox },
  { id: "schemes", label: "Schemes (YAML)", icon: FileText },
  { id: "training", label: "LLM Training & Audit", icon: Brain }
];

export default function OfficerDashboard() {
  const [authed, setAuthed] = useState(false);
  const [username, setUsername] = useState("officer");
  const [password, setPassword] = useState("change-me");
  const [authError, setAuthError] = useState("");
  const [tab, setTab] = useState("coverage");

  const [coverage, setCoverage] = useState({ rows: [], totals: {}, research_context: {} });
  const [talukFilter, setTalukFilter] = useState("");
  const [schemeFilter, setSchemeFilter] = useState("");

  const [contentItems, setContentItems] = useState([]);
  const [draftEdits, setDraftEdits] = useState({});
  const [newDraftScheme, setNewDraftScheme] = useState("pm-kisan");
  const [newDraftLang, setNewDraftLang] = useState("kn");

  const [broadcastScheme, setBroadcastScheme] = useState("pm-kisan");
  const [jobs, setJobs] = useState([]);
  const [broadcastMsg, setBroadcastMsg] = useState("");

  const [cases, setCases] = useState([]);
  const [caseReplies, setCaseReplies] = useState({});

  const [schemes, setSchemes] = useState([]);
  const [yamlEdits, setYamlEdits] = useState({});

  const [audit, setAudit] = useState({ consents: [], messages: [], audits: [] });
  const [llmStatus, setLlmStatus] = useState({ samples: 0, trained_accuracy: 0, vocab_size: 0, records: [] });
  const [trainForm, setTrainForm] = useState({ question: "", answer: "", lang: "kn", intent: "custom_qa", doc_id: "doc-custom" });
  const [statusNotice, setStatusNotice] = useState("");

  const loadAll = async () => {
    const [cov, cnt, jb, cs, sch, aud, llm] = await Promise.all([
      api.getCoverage(talukFilter, schemeFilter),
      api.getContent(),
      api.getJobs(),
      api.getCases(),
      api.getSchemes(),
      api.getAudit(),
      api.getLlmStatus()
    ]);
    setCoverage(cov);
    setContentItems(cnt.items || []);
    setJobs(jb.jobs || []);
    setCases(cs.cases || []);
    setSchemes(sch.schemes || []);
    const yMap = {};
    (sch.schemes || []).forEach((s) => {
      yMap[s.id] = s.yaml_content || "";
    });
    setYamlEdits(yMap);
    setAudit(aud);
    setLlmStatus(llm);
  };

  useEffect(() => {
    if (authed) {
      loadAll();
    }
  }, [authed, talukFilter, schemeFilter]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthError("");
    try {
      await api.officerLogin(username, password);
      setAuthed(true);
    } catch (err) {
      setAuthError(err.message);
    }
  };

  if (!authed) {
    return (
      <form onSubmit={handleLogin} className="max-w-sm mx-auto bg-white rounded-2xl border border-stone-200 p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2 text-emerald-800 font-bold text-lg">
          <ShieldCheck className="w-5 h-5" /> Officer Login
        </div>
        <div className="space-y-2 text-sm">
          <label className="block text-stone-600">Username</label>
          <input
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="w-full border border-stone-300 rounded-xl px-3 py-2"
          />
          <label className="block text-stone-600">Password</label>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full border border-stone-300 rounded-xl px-3 py-2"
          />
        </div>
        {authError && <div className="text-xs text-rose-600">{authError}</div>}
        <button type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800 text-white py-2.5 rounded-xl font-semibold text-sm">
          Sign In to KSDA Officer Portal
        </button>
      </form>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2 items-center justify-between bg-white p-2.5 rounded-2xl border border-stone-200 shadow-sm">
        <div className="flex flex-wrap gap-1.5">
          {TABS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`px-3 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
                  tab === item.id ? "bg-emerald-700 text-white" : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                }`}
              >
                <Icon className="w-3.5 h-3.5" /> {item.label}
              </button>
            );
          })}
        </div>
        <button onClick={loadAll} className="text-xs px-3 py-1.5 rounded-lg border border-stone-300 hover:bg-stone-50">
          Refresh Data
        </button>
      </div>

      {statusNotice && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-900 px-4 py-2 rounded-xl text-xs flex justify-between">
          <span>{statusNotice}</span>
          <button onClick={() => setStatusNotice("")} className="font-bold">×</button>
        </div>
      )}

      {tab === "coverage" && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="bg-white p-4 rounded-2xl border border-stone-200">
              <div className="text-xs text-stone-500">Registered Farmers</div>
              <div className="text-2xl font-bold text-stone-900">{coverage.totals?.registered ?? 0}</div>
            </div>
            <div className="bg-amber-50 p-4 rounded-2xl border border-amber-200">
              <div className="text-xs text-amber-800">Eligible but Uninformed</div>
              <div className="text-2xl font-bold text-amber-900">{coverage.totals?.eligible_uninformed ?? 0}</div>
            </div>
            <div className="bg-emerald-50 p-4 rounded-2xl border border-emerald-200">
              <div className="text-xs text-emerald-800">Informed Farmers</div>
              <div className="text-2xl font-bold text-emerald-900">{coverage.totals?.informed ?? 0}</div>
            </div>
            <div className="bg-sky-50 p-4 rounded-2xl border border-sky-200">
              <div className="text-xs text-sky-800">Applications Started</div>
              <div className="text-2xl font-bold text-sky-900">{coverage.totals?.applications_started ?? 0}</div>
            </div>
          </div>

          <div className="bg-stone-900 text-stone-100 rounded-2xl p-4 text-xs flex flex-wrap gap-4 justify-between items-center">
            <div><span className="text-emerald-400 font-bold">State Context:</span> {coverage.research_context?.fruits_farmers}</div>
            <div><span className="text-emerald-400 font-bold">Receiving at least 1 scheme:</span> {coverage.research_context?.receiving_at_least_one_pct}%</div>
            <div><span className="text-amber-300 font-bold">Gap:</span> {coverage.research_context?.left_out_estimate}</div>
          </div>

          <div className="bg-white rounded-2xl border border-stone-200 p-4 space-y-3">
            <div className="flex flex-wrap gap-2">
              <select value={talukFilter} onChange={(e) => setTalukFilter(e.target.value)} className="border border-stone-300 rounded-lg px-3 py-1.5 text-xs">
                <option value="">All Taluks</option>
                <option value="Mandya">Mandya</option>
                <option value="Hassan">Hassan</option>
                <option value="Tumakuru">Tumakuru</option>
              </select>
              <select value={schemeFilter} onChange={(e) => setSchemeFilter(e.target.value)} className="border border-stone-300 rounded-lg px-3 py-1.5 text-xs">
                <option value="">All Schemes</option>
                {schemes.map((s) => (
                  <option key={s.id} value={s.id}>{s.id}</option>
                ))}
              </select>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-stone-50 text-stone-600 border-b">
                  <tr>
                    <th className="p-2.5">Taluk</th>
                    <th className="p-2.5">Hobli</th>
                    <th className="p-2.5">Village</th>
                    <th className="p-2.5">Registered</th>
                    <th className="p-2.5">Eligible Uninformed</th>
                    <th className="p-2.5">Informed</th>
                    <th className="p-2.5">Apps Started</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {coverage.rows.map((r, i) => (
                    <tr key={i} className="hover:bg-stone-50">
                      <td className="p-2.5 font-medium">{r.taluk}</td>
                      <td className="p-2.5">{r.hobli}</td>
                      <td className="p-2.5">{r.village}</td>
                      <td className="p-2.5">{r.registered}</td>
                      <td className="p-2.5 font-bold text-amber-700">{r.eligible_uninformed}</td>
                      <td className="p-2.5 text-emerald-700">{r.informed}</td>
                      <td className="p-2.5">{r.applications_started}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {tab === "approvals" && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-stone-200 p-4 flex flex-wrap gap-2 items-center">
            <select value={newDraftScheme} onChange={(e) => setNewDraftScheme(e.target.value)} className="border border-stone-300 rounded-lg px-3 py-1.5 text-xs">
              {schemes.map((s) => (
                <option key={s.id} value={s.id}>{s.name_en}</option>
              ))}
            </select>
            <select value={newDraftLang} onChange={(e) => setNewDraftLang(e.target.value)} className="border border-stone-300 rounded-lg px-3 py-1.5 text-xs">
              <option value="kn">Kannada</option>
              <option value="en">English</option>
            </select>
            <button
              onClick={async () => {
                await api.createContent(newDraftScheme, newDraftLang, "video");
                setStatusNotice("Draft script generated from official YAML facts.");
                await loadAll();
              }}
              className="bg-emerald-700 text-white px-3 py-1.5 rounded-lg text-xs font-semibold"
            >
              Generate New Script Draft
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {contentItems.map((it) => (
              <div key={it.id} className="bg-white rounded-2xl border border-stone-200 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="font-bold text-sm">#{it.id} {it.scheme_id} ({it.lang})</div>
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                    it.status === "approved" ? "bg-emerald-100 text-emerald-800" : it.status === "rejected" ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-800"
                  }`}>
                    {it.status}
                  </span>
                </div>
                <textarea
                  rows={4}
                  value={draftEdits[it.id] ?? it.draft}
                  onChange={(e) => setDraftEdits((prev) => ({ ...prev, [it.id]: e.target.value }))}
                  className="w-full border border-stone-300 rounded-xl p-2.5 text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={async () => {
                      await api.approveContent(it.id, true, draftEdits[it.id] ?? it.draft);
                      setStatusNotice(`Content #${it.id} approved.`);
                      await loadAll();
                    }}
                    className="bg-emerald-700 text-white px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    onClick={async () => {
                      await api.approveContent(it.id, false, draftEdits[it.id] ?? it.draft);
                      await loadAll();
                    }}
                    className="bg-rose-600 text-white px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Reject
                  </button>
                  {it.status === "approved" && (
                    <button
                      onClick={async () => {
                        const res = await api.generateVideo(it.id);
                        setStatusNotice(`9:16 MP4 generated: ${res.media_path}`);
                        await loadAll();
                      }}
                      className="bg-amber-600 text-white px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1"
                    >
                      <Film className="w-3.5 h-3.5" /> Render 9:16 MP4
                    </button>
                  )}
                </div>
                {it.media_path && (
                  <video src={it.media_path} controls className="w-44 rounded-xl border border-stone-300 mx-auto" />
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "broadcast" && (
        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-stone-200 p-4 flex flex-wrap gap-2 items-center">
            <select value={broadcastScheme} onChange={(e) => setBroadcastScheme(e.target.value)} className="border border-stone-300 rounded-lg px-3 py-1.5 text-xs">
              {schemes.map((s) => (
                <option key={s.id} value={s.id}>{s.name_en}</option>
              ))}
            </select>
            <button
              onClick={async () => {
                const res = await api.triggerBroadcast(broadcastScheme);
                setBroadcastMsg(`Broadcast scheduled: ${res.jobs_created} matched farmers queued (${res.skipped} skipped due to consent/cap).`);
                await loadAll();
              }}
              className="bg-emerald-700 text-white px-3 py-1.5 rounded-lg text-xs font-semibold"
            >
              Send Proactive Broadcast
            </button>
            <button
              onClick={async () => {
                const res = await api.advanceBroadcast();
                setBroadcastMsg(`Fallback chain advanced for ${res.updated.length} unread jobs (WhatsApp → SMS → AI Call → Officer Task).`);
                await loadAll();
              }}
              className="bg-amber-600 text-white px-3 py-1.5 rounded-lg text-xs font-semibold"
            >
              Simulate Fallback Step (Advance Unread)
            </button>
          </div>
          {broadcastMsg && <div className="text-xs bg-sky-50 border border-sky-200 text-sky-900 p-3 rounded-xl">{broadcastMsg}</div>}
          <div className="bg-white rounded-2xl border border-stone-200 p-4 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-stone-50 border-b">
                <tr>
                  <th className="p-2">Job ID</th>
                  <th className="p-2">Scheme</th>
                  <th className="p-2">Farmer ID</th>
                  <th className="p-2">Current Channel Step</th>
                  <th className="p-2">State</th>
                  <th className="p-2">Attempts</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td className="p-2">#{j.id}</td>
                    <td className="p-2 font-medium">{j.scheme_id}</td>
                    <td className="p-2">{j.farmer_id}</td>
                    <td className="p-2 font-bold uppercase text-emerald-800">{j.step}</td>
                    <td className="p-2">{j.state}</td>
                    <td className="p-2">{j.attempts}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "inbox" && (
        <div className="space-y-3">
          {cases.length === 0 && <div className="text-sm text-stone-500">No escalated cases right now.</div>}
          {cases.map((c) => (
            <div key={c.id} className="bg-white rounded-2xl border border-stone-200 p-4 space-y-2">
              <div className="flex justify-between items-center text-xs">
                <span className="font-bold">Case #{c.id} — {c.farmer_name || "Farmer"} ({c.phone_masked}, {c.taluk || "-"})</span>
                <span className="px-2 py-0.5 rounded-full bg-stone-100 font-semibold">{c.status}</span>
              </div>
              <div className="bg-stone-50 p-2.5 rounded-xl space-y-1 text-xs">
                {c.transcript.map((tr, i) => (
                  <div key={i}><span className="font-bold">{tr.sender}:</span> {tr.text}</div>
                ))}
              </div>
              <div className="flex gap-2">
                <input
                  value={caseReplies[c.id] || ""}
                  onChange={(e) => setCaseReplies((prev) => ({ ...prev, [c.id]: e.target.value }))}
                  placeholder="Write officer reply..."
                  className="flex-1 border border-stone-300 rounded-lg px-3 py-1.5 text-xs"
                />
                <button
                  onClick={async () => {
                    await api.replyCase(c.id, caseReplies[c.id] || "Contact your local RSK.", true);
                    setStatusNotice(`Case #${c.id} replied and closed.`);
                    await loadAll();
                  }}
                  className="bg-emerald-700 text-white px-3 py-1.5 rounded-lg text-xs font-semibold"
                >
                  Reply & Close
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "schemes" && (
        <div className="space-y-4">
          {schemes.map((s) => (
            <div key={s.id} className="bg-white rounded-2xl border border-stone-200 p-4 space-y-2">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <div>
                  <span className="font-bold text-sm">{s.name_en}</span>
                  <span className="ml-2 text-xs text-stone-500">({s.id})</span>
                </div>
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-stone-500">Last verified: {s.last_verified}</span>
                  {s.verify && (
                    <span className="bg-amber-100 text-amber-900 px-2 py-0.5 rounded-full font-semibold">
                      verify: true (illustrative)
                    </span>
                  )}
                </div>
              </div>
              <textarea
                rows={8}
                value={yamlEdits[s.id] ?? ""}
                onChange={(e) => setYamlEdits((prev) => ({ ...prev, [s.id]: e.target.value }))}
                className="w-full font-mono text-xs border border-stone-300 rounded-xl p-2.5 bg-stone-50"
              />
              <button
                onClick={async () => {
                  await api.updateScheme(s.id, yamlEdits[s.id]);
                  setStatusNotice(`Saved YAML for ${s.id}`);
                  await loadAll();
                }}
                className="bg-emerald-700 text-white px-3 py-1.5 rounded-lg text-xs font-semibold"
              >
                Save Scheme YAML
              </button>
            </div>
          ))}
        </div>
      )}

      {tab === "training" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white rounded-2xl border border-stone-200 p-4 space-y-3">
            <div className="flex justify-between items-center">
              <h3 className="font-bold text-sm">Train Bilingual LLM (Kannada & English QA)</h3>
              <span className="text-xs bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full font-semibold">
                Accuracy: {(llmStatus.trained_accuracy * 100).toFixed(1)}% ({llmStatus.samples} pairs)
              </span>
            </div>
            <div className="space-y-2 text-xs">
              <input
                value={trainForm.question}
                onChange={(e) => setTrainForm({ ...trainForm, question: e.target.value })}
                placeholder="Question in Kannada or English..."
                className="w-full border border-stone-300 rounded-lg px-3 py-2"
              />
              <textarea
                rows={2}
                value={trainForm.answer}
                onChange={(e) => setTrainForm({ ...trainForm, answer: e.target.value })}
                placeholder="Verified answer (do not invent amounts)..."
                className="w-full border border-stone-300 rounded-lg px-3 py-2"
              />
              <div className="flex gap-2">
                <select
                  value={trainForm.lang}
                  onChange={(e) => setTrainForm({ ...trainForm, lang: e.target.value })}
                  className="border border-stone-300 rounded-lg px-2 py-1.5"
                >
                  <option value="kn">Kannada (kn)</option>
                  <option value="en">English (en)</option>
                </select>
                <input
                  value={trainForm.intent}
                  onChange={(e) => setTrainForm({ ...trainForm, intent: e.target.value })}
                  placeholder="Intent tag"
                  className="flex-1 border border-stone-300 rounded-lg px-2 py-1.5"
                />
                <button
                  onClick={async () => {
                    if (!trainForm.question || !trainForm.answer) return;
                    const res = await api.trainLlm(trainForm);
                    setTrainForm({ ...trainForm, question: "", answer: "" });
                    setStatusNotice(`Model retrained: ${res.metrics.samples} samples, accuracy ${(res.metrics.accuracy * 100).toFixed(1)}%`);
                    await loadAll();
                  }}
                  className="bg-emerald-700 text-white px-3 py-1.5 rounded-lg font-semibold"
                >
                  Add & Retrain
                </button>
              </div>
            </div>
            <div className="max-h-56 overflow-y-auto space-y-1.5 text-xs">
              {llmStatus.records.map((r) => (
                <div key={r.id} className="p-2 bg-stone-50 rounded-lg border border-stone-200">
                  <div className="font-semibold text-emerald-800">[{r.lang}] {r.intent} — {r.question}</div>
                  <div className="text-stone-600">{r.answer}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-stone-200 p-4 space-y-3">
            <h3 className="font-bold text-sm">Consent & Message Audit Logs</h3>
            <div className="max-h-44 overflow-y-auto text-xs space-y-1 border-b pb-2">
              {audit.consents.slice(0, 15).map((c) => (
                <div key={c.id} className="flex justify-between text-stone-700">
                  <span>Farmer #{c.farmer_id}: <strong>{c.action}</strong> ({c.scope})</span>
                  <span className="text-stone-400">{c.created_at.slice(0, 19)}</span>
                </div>
              ))}
            </div>
            <div className="max-h-44 overflow-y-auto text-xs space-y-1">
              {audit.messages.slice(0, 15).map((m) => (
                <div key={m.id} className="text-stone-700">
                  <span className="font-semibold uppercase">[{m.channel}/{m.direction}]</span> Farmer #{m.farmer_id}: {m.body.slice(0, 80)}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

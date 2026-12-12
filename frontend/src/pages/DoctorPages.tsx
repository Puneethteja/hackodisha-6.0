import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  AudioLines,
  Check,
  CheckCircle2,
  ChevronRight,
  FileCheck2,
  FileText,
  LoaderCircle,
  MessageSquareText,
  Mic,
  MicOff,
  RefreshCw,
  Search,
  ShieldAlert,
  Wifi,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ConnectionStatus, EmptyState, LoadingState, Notice, PageTitle, StatusTag } from "../components/ui";
import { useSessionSocket } from "../hooks/useSessionSocket";
import { ApiError, api } from "../lib/api";
import { enqueueEvent } from "../lib/offlineQueue";
import type { CareEvent, CareSession, ClinicalReport, EmergencyAlert, InstructionCard } from "../types";

interface SessionSummary {
  session: CareSession;
  report: ClinicalReport | null;
  alerts: EmergencyAlert[];
}

async function optionalReport(sessionId: string): Promise<ClinicalReport | null> {
  try {
    return await api.getReport(sessionId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

async function loadSessionSummaries(): Promise<SessionSummary[]> {
  const { sessions } = await api.listSessions();
  return Promise.all(sessions.map(async (session) => {
    const [report, alertResult] = await Promise.all([
      optionalReport(session.id),
      api.getAlerts(session.id),
    ]);
    return { session, report, alerts: alertResult.alerts };
  }));
}

export function DoctorOverview() {
  const [summaries, setSummaries] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      setSummaries(await loadSessionSummaries());
      setError("");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load the clinic overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const active = summaries.filter(({ session }) => session.status === "created" || session.status === "intake").length;
  const needsReview = summaries.filter(({ report }) => report && report.reviewStatus === "draft").length;
  const openAlerts = summaries.reduce((count, item) => count + item.alerts.filter((alert) => alert.status === "open").length, 0);

  return (
    <div className="doctor-page">
      <PageTitle eyebrow="CLINIC OVERVIEW" title="Good day, care team" description="A clear view of current sessions and items needing clinician review." actions={<button className="button button--secondary" onClick={() => void refresh()}><RefreshCw size={16} />Refresh</button>} />
      {error && <Notice tone="critical" title="Could not load live data">{error}</Notice>}
      {loading ? <LoadingState label="Loading real session data…" /> : (
        <>
          <div className="stat-grid">
            <StatCard label="Active sessions" value={active} detail={`${summaries.length} total in this workspace`} icon={<Wifi size={19} />} />
            <StatCard label="Reports to review" value={needsReview} detail="Draft reports from the backend" icon={<FileText size={19} />} />
            <StatCard label="Open alerts" value={openAlerts} detail="From the current draft ruleset" icon={<AlertTriangle size={19} />} tone={openAlerts > 0 ? "red" : "neutral"} />
          </div>
          <section className="dashboard-section panel">
            <div className="section-title-row"><div><span className="eyebrow">LIVE WORKLIST</span><h2>Recent sessions</h2></div><Link className="text-link" to="/doctor/sessions">All sessions <ArrowRight size={16} /></Link></div>
            {summaries.length === 0 ? (
              <EmptyState title="No sessions yet">Sessions created by the patient kiosk will appear here. No sample statistics are shown.</EmptyState>
            ) : (
              <div className="session-table-wrap"><SessionTable summaries={summaries.slice(0, 6)} /></div>
            )}
          </section>
          <div className="doctor-disclaimer"><ShieldAlert size={16} /><span>Emergency rules are draft and pending clinician review. The report is an intake aid, not a diagnosis.</span></div>
        </>
      )}
    </div>
  );
}

export function SessionDirectory() {
  const [summaries, setSummaries] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const refresh = useCallback(async () => {
    try {
      setSummaries(await loadSessionSummaries());
      setError("");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load sessions.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const filtered = summaries.filter(({ session }) => {
    const matchesText = `${session.id} ${session.patientId ?? ""}`.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = statusFilter === "all" || session.status === statusFilter;
    return matchesText && matchesStatus;
  });

  return (
    <div className="doctor-page">
      <PageTitle eyebrow="WORKLIST" title="Sessions" description="Patient sessions returned by the backend. Synthetic sessions are clearly marked." actions={<button className="button button--secondary" onClick={() => void refresh()}><RefreshCw size={16} />Refresh</button>} />
      {error && <Notice tone="critical">{error}</Notice>}
      <div className="list-toolbar panel">
        <label className="search-field"><Search size={17} /><span className="sr-only">Search sessions</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search by session or patient reference" /></label>
        <label className="filter-field"><span className="sr-only">Filter by session status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="all">All statuses</option><option value="created">Created</option><option value="intake">Intake</option><option value="closed">Closed</option><option value="expired">Expired</option></select></label>
      </div>
      {loading ? <LoadingState label="Loading sessions…" /> : filtered.length === 0 ? (
        <EmptyState title={summaries.length ? "No matching sessions" : "No sessions available"}>Try a different search or open the patient kiosk to create a clearly labelled synthetic demo session.</EmptyState>
      ) : <section className="panel session-table-wrap"><SessionTable summaries={filtered} /></section>}
    </div>
  );
}

export function AlertDirectory() {
  const [summaries, setSummaries] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try {
      const all = await loadSessionSummaries();
      setSummaries(all.filter((summary) => summary.alerts.length > 0));
      setError("");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load alert data.");
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  const items = summaries.flatMap((summary) => summary.alerts.map((alert) => ({ summary, alert })));
  return (
    <div className="doctor-page">
      <PageTitle eyebrow="RULE-BASED FLAGS" title="Emergency alerts" description="Alerts reflect draft rules only and require clinician review. They do not diagnose." actions={<button className="button button--secondary" onClick={() => void refresh()}><RefreshCw size={16} />Refresh</button>} />
      <Notice tone="warning" title="Draft ruleset — not clinically reviewed">R1–R7 are pending clinician review. Use professional judgment and local protocols.</Notice>
      {error && <Notice tone="critical">{error}</Notice>}
      {loading ? <LoadingState label="Loading alert data…" /> : items.length === 0 ? (
        <EmptyState title="No alerts reported">No backend alert records were found for the listed sessions.</EmptyState>
      ) : (
        <div className="alert-list">
          {items.map(({ summary, alert }) => (
            <article className={`alert-card alert-card--${alert.level}`} key={alert.id}>
              <div className="alert-card-icon"><AlertTriangle size={20} /></div>
              <div className="alert-card-body"><div className="alert-card-heading"><StatusTag tone={alert.level === "red" ? "red" : "amber"}>{alert.level.toUpperCase()} alert</StatusTag><b>Rule {alert.ruleId}</b><span>{alert.status}</span></div><p>Session <Link to={`/doctor/sessions/${summary.session.id}`}>{summary.session.id.slice(0, 8)}</Link> · {summary.session.synthetic ? "Synthetic demo" : "Session"}</p><small>Rules version {summary.report?.emergencyFlags.rulesVersion ?? "draft"} · Matched rule from backend evaluation</small></div>
              <Link className="icon-button" aria-label={`Review session ${summary.session.id}`} to={`/doctor/sessions/${summary.session.id}`}><ChevronRight size={19} /></Link>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export function SessionWorkspace() {
  const { sessionId = "" } = useParams();
  const [session, setSession] = useState<CareSession | null>(null);
  const [report, setReport] = useState<ClinicalReport | null>(null);
  const [alerts, setAlerts] = useState<EmergencyAlert[]>([]);
  const [cards, setCards] = useState<InstructionCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (!sessionId) return;
    try {
      const [sessionResult, reportResult, alertResult, instructionResult] = await Promise.all([
        api.getSession(sessionId, "doctor"),
        optionalReport(sessionId),
        api.getAlerts(sessionId),
        api.listInstructions(sessionId, "doctor"),
      ]);
      setSession(sessionResult);
      setReport(reportResult);
      setAlerts(alertResult.alerts);
      setCards(instructionResult.cards);
      setError("");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Could not load this session.");
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  const onEvent = useCallback((_event: CareEvent) => { void refresh(); }, [refresh]);
  const { status: socketStatus } = useSessionSocket(sessionId || null, onEvent);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 20000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function generateReport() {
    setWorking(true);
    setError("");
    try {
      setReport(await api.generateReport(sessionId));
    } catch (reportError) {
      setError(reportError instanceof Error ? reportError.message : "Could not generate the report.");
    } finally {
      setWorking(false);
    }
  }

  async function markReviewed() {
    setWorking(true);
    try {
      setReport(await api.reviewReport(sessionId));
    } catch (reviewError) {
      setError(reviewError instanceof Error ? reviewError.message : "Could not update report review status.");
    } finally {
      setWorking(false);
    }
  }

  if (loading) return <LoadingState label="Loading session…" />;
  if (error && !session) return <div className="doctor-page"><Notice tone="critical">{error}</Notice><Link className="text-link" to="/doctor/sessions"><ArrowLeft size={16} />Back to sessions</Link></div>;
  if (!session) return <EmptyState title="Session not found">This session could not be loaded from the backend.</EmptyState>;

  const confirmed = report?.confirmedClinicalSummary;
  const confirmedSlots = [
    ...(confirmed?.symptoms ?? []),
    ...(confirmed?.associatedSymptoms ?? []),
    ...(confirmed?.history ?? []),
  ];

  return (
    <div className="doctor-page doctor-session-page">
      <Link className="back-link" to="/doctor/sessions"><ArrowLeft size={16} />All sessions</Link>
      <PageTitle
        eyebrow={session.synthetic ? "SYNTHETIC SESSION" : "PATIENT SESSION"}
        title={`Session ${session.id.slice(0, 8)}`}
        description={`Created ${formatDate(session.createdAt)} · Consent ${session.consent.granted ? "recorded" : "not recorded"} · Status ${session.status}`}
        actions={<ConnectionStatus status={socketStatus} />}
      />
      {error && <Notice tone="critical">{error}</Notice>}
      {alerts.some((alert) => alert.level === "red" && alert.status === "open") && (
        <Notice tone="critical" title="Red alert — clinician review required">
          Open draft-rule alert(s): {alerts.filter((alert) => alert.level === "red" && alert.status === "open").map((alert) => alert.ruleId).join(", ")}. These are flags, not a diagnosis.
        </Notice>
      )}
      {alerts.some((alert) => alert.level === "amber" && alert.status === "open") && (
        <Notice tone="warning" title="Amber alert — clinician review required">
          Open draft-rule alert(s): {alerts.filter((alert) => alert.level === "amber" && alert.status === "open").map((alert) => alert.ruleId).join(", ")}.
        </Notice>
      )}
      <div className="session-workspace-grid">
        <aside className="session-meta-column">
          <section className="panel session-meta-card">
            <span className="eyebrow">SESSION DETAILS</span>
            <dl className="metadata-list">
              <div><dt>Session ID</dt><dd className="mono">{session.id}</dd></div>
              <div><dt>Patient reference</dt><dd>{session.patientId || "Not provided"}</dd></div>
              <div><dt>Doctor</dt><dd>{session.doctorId || "Not assigned"}</dd></div>
              <div><dt>Consent</dt><dd>{session.consent.granted ? "Granted" : "Not granted"}</dd></div>
              <div><dt>Last activity</dt><dd>{formatDate(session.updatedAt)}</dd></div>
            </dl>
          </section>
          <section className="panel report-provenance-card">
            <span className="eyebrow">COMMUNICATION</span>
            {report?.communicationProvenance.length ? report.communicationProvenance.map((item, index) => (
              <div className="provenance-item" key={`${item.name}-${item.ts}-${index}`}>
                <span className="provenance-icon">{item.source === "sign" ? <span className="tiny-sign">ISL</span> : <MessageSquareText size={16} />}</span>
                <div><b>{fieldLabel(item.name)}</b><small>{item.source === "sign" ? `Sign · ${Math.round((item.confidence ?? 0) * 100)}% model confidence` : "Tap / manual input"}</small></div>
              </div>
            )) : <p className="muted-copy">Provenance appears after a report is generated.</p>}
          </section>
        </aside>

        <section className="panel clinical-report-panel">
          <div className="section-title-row"><div><span className="eyebrow">CLINICAL INTAKE AID</span><h2>Patient report</h2></div><StatusTag tone={report?.reviewStatus === "reviewed" ? "green" : "amber"}>{report?.reviewStatus ?? "Not generated"}</StatusTag></div>
          {!report ? (
            <EmptyState title="Report not generated">Only patient-confirmed slots are included in the confirmed summary.</EmptyState>
          ) : (
            <>
              <div className="report-confirmed-banner"><CheckCircle2 size={17} /><span>Confirmed by the patient</span></div>
              <dl className="report-fields">
                <ReportField label="Symptoms">{confirmedSlots.length ? confirmedSlots.map((slot) => String(slot.value)).join(", ") : null}</ReportField>
                <ReportField label="Location">{confirmed?.location}</ReportField>
                <ReportField label="Severity">{confirmed?.severity}</ReportField>
                <ReportField label="Duration">{confirmed?.duration}</ReportField>
                <ReportField label="Associated symptoms">{confirmed?.associatedSymptoms.map((slot) => String(slot.value)).join(", ")}</ReportField>
                <ReportField label="Relevant history">{confirmed?.history.map((slot) => `${slot.name}: ${String(slot.value)}`).join(", ")}</ReportField>
              </dl>
              {report.unconfirmedInformation.length > 0 && (
                <div className="unconfirmed-box"><b>Not confirmed — excluded from clinical summary</b>{report.unconfirmedInformation.map((slot) => <span key={slot.id}>{slot.name}: {String(slot.value)}</span>)}</div>
              )}
              {report.pendingQuestions.length > 0 && <div className="pending-questions"><b>Unanswered questions</b>{report.pendingQuestions.map((question) => <span key={question}>{question}</span>)}</div>}
              <div className="report-footer"><small>Generated {formatDate(report.timestamp)} · Rules {report.emergencyFlags.rulesVersion} · {report.emergencyFlags.clinicianReviewed ? "Clinician reviewed" : "Pending clinician review"}</small><p>{report.disclaimer}</p></div>
              {report.reviewStatus !== "reviewed" && <button className="button button--primary button--wide" disabled={working} onClick={() => void markReviewed()}><CheckCircle2 size={16} />Mark report reviewed</button>}
            </>
          )}
          <div className="report-actions">
            {!report && <button className="button button--primary" disabled={working} onClick={() => void generateReport()}>{working ? <LoaderCircle className="spin" size={16} /> : <FileCheck2 size={16} />}Generate from confirmed details</button>}
            {report && <Link className="button button--secondary" to={`/doctor/sessions/${session.id}#instructions`}>Create instructions <ArrowRight size={16} /></Link>}
          </div>
          <Notice tone="warning">This report is an intake aid, not a diagnosis. Missing information is left unanswered.</Notice>
        </section>
      </div>

      <InstructionWorkspace
        sessionId={sessionId}
        cards={cards}
        onCardsChanged={() => void refresh()}
        onError={setError}
      />
    </div>
  );
}

function InstructionWorkspace({
  sessionId,
  cards,
  onCardsChanged,
  onError,
}: {
  sessionId: string;
  cards: InstructionCard[];
  onCardsChanged: () => void;
  onError: (message: string) => void;
}) {
  const [transcript, setTranscript] = useState("");
  const [provider, setProvider] = useState<"rules" | "llm">("rules");
  const [drafting, setDrafting] = useState(false);
  const [speechActive, setSpeechActive] = useState(false);
  const [speechNote, setSpeechNote] = useState("");
  const [providerAvailable, setProviderAvailable] = useState(false);
  const [savedTranscript, setSavedTranscript] = useState(false);
  const speechRef = useRef<SpeechRecognitionLike | null>(null);
  const speechLanguageRef = useRef("en-IN");

  useEffect(() => {
    void api.providerStatus().then((status) => {
      setProviderAvailable(status.featherless.configured);
    }).catch(() => setProviderAvailable(false));
    return () => speechRef.current?.stop();
  }, []);

  async function startBrowserSpeech() {
    const host = window as Window & {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    const Constructor = host.SpeechRecognition ?? host.webkitSpeechRecognition;
    if (!Constructor) {
      setSpeechNote("Browser speech recognition is unavailable. Use typed transcript instead.");
      return;
    }
    const recognition = new Constructor();
    recognition.lang = speechLanguageRef.current;
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      let finalText = "";
      let interimText = "";
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const result = event.results[index];
        if (!result) continue;
        if (result.isFinal) finalText += result[0]?.transcript ?? "";
        else interimText += result[0]?.transcript ?? "";
      }
      if (finalText) {
        setTranscript((current) => `${current}${current.trim() ? " " : ""}${finalText.trim()}`.trim());
        setSavedTranscript(false);
      }
      if (interimText) setSpeechNote(`Listening: ${interimText}`);
      else if (finalText) setSpeechNote("Browser transcript received. Review and edit before using.");
    };
    recognition.onerror = (event) => {
      setSpeechActive(false);
      setSpeechNote(`Browser speech issue: ${event.error}. Type the transcript if needed.`);
    };
    recognition.onend = () => setSpeechActive(false);
    speechRef.current = recognition;
    try {
      recognition.start();
      setSpeechActive(true);
      setSpeechNote("Browser speech recognition is active. Review its words before drafting.");
    } catch (error) {
      setSpeechNote(error instanceof Error ? error.message : "Could not start browser speech recognition.");
    }
  }

  async function saveTranscriptEvent() {
    if (!transcript.trim()) return;
    try {
      const result = await enqueueEvent(sessionId, "stt.final", {
        text: transcript.trim(),
        language: speechLanguageRef.current,
        source: "doctor-reviewed-transcript",
        provider: "typed-or-browser",
      }, "doctor");
      setSavedTranscript(true);
      setSpeechNote(result.pending ? "Transcript saved locally and queued for backend synchronization." : "Reviewed transcript synchronized.");
      if (result.syncError) onError(result.syncError);
    } catch (error) {
      onError(error instanceof Error ? error.message : "Could not save transcript.");
    }
  }

  async function draft() {
    if (!transcript.trim()) return;
    setDrafting(true);
    onError("");
    try {
      const result = await api.draftInstructions(sessionId, transcript.trim(), provider);
      setSpeechNote(result.verify_manually ? "Drafts need manual verification. Cards cannot be approved until validated." : "Cards passed transcript checks. Review every field and approve explicitly.");
      onCardsChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Could not draft instructions.");
    } finally {
      setDrafting(false);
    }
  }

  async function approve(card: InstructionCard) {
    if (!card.validated) return;
    try {
      const approved = await api.approveInstruction(sessionId, card.id);
      const result = await enqueueEvent(sessionId, "instruction.delivered", { card: approved, cardId: approved.id }, "doctor");
      if (result.syncError) onError(result.syncError);
      onCardsChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "Could not approve and send this card.");
    }
  }

  return (
    <section className="instruction-workspace panel" id="instructions">
      <div className="section-title-row"><div><span className="eyebrow">DOCTOR → PATIENT</span><h2>Communication & instructions</h2></div><span className="instruction-safety"><ShieldAlert size={15} />Approval required</span></div>
      <div className="communication-grid">
        <div className="transcript-panel">
          <div className="subsection-heading"><AudioLines size={18} /><div><h3>Captions and transcript</h3><p>Review and edit text before drafting an instruction.</p></div></div>
          <div className="speech-controls">
            <label className="field-label">Speech language
              <select className="text-input" value={speechLanguageRef.current} onChange={(event) => { speechLanguageRef.current = event.target.value; }}>
                <option value="en-IN">English (India)</option><option value="hi-IN">Hindi (India)</option>
              </select>
            </label>
            {!speechActive ? (
              <button className="button button--secondary" onClick={() => void startBrowserSpeech()}><Mic size={16} />Use browser captions</button>
            ) : (
              <button className="button button--danger" onClick={() => { speechRef.current?.stop(); setSpeechActive(false); }}><MicOff size={16} />Stop captions</button>
            )}
          </div>
          <div className="provider-fallback" role="status">
            <span className={`provider-led${providerAvailable ? " provider-led--ready" : ""}`} />
            <span>Gnani Vachana: {providerAvailable ? "configured; live provider integration is not verified" : "not configured"}.</span>
            <span>Fallback: browser captions, then typed text.</span>
          </div>
          <label className="field-label transcript-label">Doctor-reviewed transcript
            <textarea className="text-input transcript-area" value={transcript} onChange={(event) => { setTranscript(event.target.value); setSavedTranscript(false); }} maxLength={10000} placeholder="Type or review the transcript. No transcript is fabricated." />
          </label>
          {speechNote && <p className="speech-note" role="status">{speechNote}</p>}
          <div className="transcript-actions">
            <button className="button button--secondary button--small" disabled={!transcript.trim()} onClick={() => void saveTranscriptEvent()}>{savedTranscript ? <Check size={15} /> : <MessageSquareText size={15} />}{savedTranscript ? "Transcript saved" : "Save transcript"}</button>
            <button className="button button--quiet button--small" disabled={!transcript} onClick={() => { setTranscript(""); setSavedTranscript(false); }}>Clear</button>
          </div>
        </div>
        <div className="draft-panel">
          <div className="subsection-heading"><FileCheck2 size={18} /><div><h3>Instruction card builder</h3><p>Rule-based by default. LLM drafts use the same validator.</p></div></div>
          <label className="field-label">Drafting method
            <select className="text-input" value={provider} onChange={(event) => setProvider(event.target.value as "rules" | "llm")}>
              <option value="rules">Deterministic rules</option>
              <option value="llm">Optional FeatherlessAI{providerAvailable ? "" : " · unavailable"}</option>
            </select>
          </label>
          {provider === "llm" && <Notice tone="warning">LLM drafting is optional and may fall back to rules. It cannot diagnose, interpret patient signs or bypass transcript validation.</Notice>}
          <button className="button button--primary button--wide" disabled={!transcript.trim() || drafting} onClick={() => void draft()}>
            {drafting ? <LoaderCircle className="spin" size={16} /> : <FileCheck2 size={16} />}Draft cards from transcript
          </button>
          <p className="small-note">Medication names, numbers, dosage and timing must appear in the source transcript. Invalid drafts cannot be approved.</p>
        </div>
      </div>
      <div className="instruction-card-list">
        <div className="section-title-row section-title-row--compact"><div><span className="eyebrow">SAVED CARDS</span><h3>Preview and approval</h3></div><span className="small-note">{cards.length} cards</span></div>
        {cards.length === 0 ? (
          <EmptyState title="No instruction cards yet">Use a reviewed transcript to draft cards. Nothing is sent until the doctor explicitly approves it.</EmptyState>
        ) : cards.map((card) => (
          <article className="instruction-card-preview" key={card.id}>
            <div className="instruction-card-head"><div><StatusTag tone={card.validated ? "green" : "amber"}>{card.validated ? "Validated" : "Manual review required"}</StatusTag><StatusTag tone={card.doctorApproved ? "blue" : "neutral"}>{card.doctorApproved ? card.deliveryStatus : "Approval pending"}</StatusTag></div><b>{card.type.replaceAll("_", " ")}</b></div>
            <div className="instruction-params">
              {Object.entries(card.params).map(([key, value]) => <span key={key}><small>{fieldLabel(key)}</small><b>{String(value)}</b></span>)}
            </div>
            <details className="source-details"><summary>View source transcript and checks</summary><blockquote>{card.sourceSpan}</blockquote>{card.validationReasons?.map((reason) => <p className="validation-reason" key={reason}>{reason}</p>)}</details>
            {card.validated && !card.doctorApproved ? (
              <button className="button button--primary button--small" onClick={() => void approve(card)}><CheckCircle2 size={15} />Approve and deliver</button>
            ) : card.doctorApproved ? (
              <p className="approved-status"><CheckCircle2 size={15} />Doctor approved · {card.acknowledgementStatus ? `Patient: ${card.acknowledgementStatus}` : "Awaiting patient acknowledgement"}</p>
            ) : <p className="validation-reason">Not approved. Resolve validation reasons or provide a corrected source transcript.</p>}
          </article>
        ))}
      </div>
    </section>
  );
}

function SessionTable({ summaries }: { summaries: SessionSummary[] }) {
  return (
    <table className="session-table">
      <thead><tr><th>Session</th><th>Status</th><th>Report</th><th>Alerts</th><th>Last activity</th><th><span className="sr-only">Actions</span></th></tr></thead>
      <tbody>
        {summaries.map(({ session, report, alerts }) => {
          const critical = alerts.some((alert) => alert.level === "red" && alert.status === "open");
          return (
            <tr key={session.id}>
              <td><Link className="session-id-link" to={`/doctor/sessions/${session.id}`}>{session.id.slice(0, 8)}</Link><small>{session.synthetic ? "Synthetic demo" : session.patientId || "No patient reference"}</small></td>
              <td><StatusTag tone={session.status === "intake" ? "blue" : "neutral"}>{session.status}</StatusTag></td>
              <td>{report ? <StatusTag tone={report.reviewStatus === "reviewed" ? "green" : "amber"}>{report.reviewStatus}</StatusTag> : <span className="muted-copy">Not generated</span>}</td>
              <td>{alerts.length ? <StatusTag tone={critical ? "red" : "amber"}>{alerts.length} {critical ? "critical" : "flagged"}</StatusTag> : <span className="muted-copy">None</span>}</td>
              <td>{formatDate(session.updatedAt)}</td>
              <td><Link className="icon-button" to={`/doctor/sessions/${session.id}`} aria-label={`Open session ${session.id}`}><ChevronRight size={18} /></Link></td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function StatCard({ label, value, detail, icon, tone = "neutral" }: { label: string; value: number; detail: string; icon: React.ReactNode; tone?: "neutral" | "red" }) {
  return <article className={`stat-card${tone === "red" ? " stat-card--red" : ""}`}><div className="stat-card-top"><span>{label}</span><span className="stat-card-icon">{icon}</span></div><strong>{value}</strong><small>{detail}</small></article>;
}

function ReportField({ label, children }: { label: string; children: unknown }) {
  const display = children === null || children === undefined || children === "" || (Array.isArray(children) && children.length === 0);
  return <div className="report-field"><dt>{label}</dt><dd className={display ? "report-empty-value" : ""}>{display ? "Not provided" : Array.isArray(children) ? children.join(", ") : String(children)}</dd></div>;
}

function fieldLabel(value: string): string {
  return value.replaceAll("_", " ").replace(/^\w/, (letter) => letter.toUpperCase());
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unknown" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

interface SpeechRecognitionAlternativeLike { transcript: string }
interface SpeechRecognitionResultLike extends ArrayLike<SpeechRecognitionAlternativeLike> { isFinal: boolean }
interface SpeechRecognitionEventLike { resultIndex: number; results: ArrayLike<SpeechRecognitionResultLike> }
interface SpeechRecognitionErrorLike { error: string }
interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorLike) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}

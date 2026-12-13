import {
  ArrowLeft,
  ArrowRight,
  Camera,
  Check,
  CheckCircle2,
  CircleHelp,
  Hand,
  Heart,
  LoaderCircle,
  LockKeyhole,
  MessageCircle,
  RotateCcw,
  ShieldCheck,
  Trash2,
  Volume2,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router-dom";
import type { Candidate, Decision, QualityHint, SignalCareRecognizer } from "@signalcare/recognition";
import { AuthForm } from "../components/AuthForm";
import { Brand, ConnectionStatus, DemoNotice, EmptyState, NetworkStatus, Notice, StatusTag } from "../components/ui";
import { useConnectivity } from "../hooks/useConnectivity";
import { useSessionSocket } from "../hooks/useSessionSocket";
import { api, ApiError, getAuthToken } from "../lib/api";
import { enqueueEvent, queuedEvents } from "../lib/offlineQueue";
import type { CareEvent, CareSession, ClinicalSlot, InstructionCard } from "../types";

const SESSION_KEY = "signalcare.patient-session";
const isDemoMode = import.meta.env.DEV && import.meta.env.VITE_DEMO_MODE !== "false";
const LABELS: Record<string, { en: string; hi: string }> = {
  PAIN: { en: "Pain", hi: "दर्द" },
  HELP: { en: "I need help", hi: "मुझे मदद चाहिए" },
  BREATHLESS: { en: "Breathing difficulty", hi: "साँस लेने में कठिनाई" },
  FEVER: { en: "Fever", hi: "बुखार" },
  VOMIT: { en: "Nausea or vomiting", hi: "उल्टी या मतली" },
  BLEEDING: { en: "Bleeding", hi: "खून बहना" },
  DIZZY: { en: "Dizziness", hi: "चक्कर" },
  COUGH: { en: "Cough", hi: "खाँसी" },
  WEAKNESS: { en: "Weakness", hi: "कमज़ोरी" },
  OTHER: { en: "Something else", hi: "कुछ और" },
};

const COPY = {
  en: {
    welcome: "Welcome to SIGNAL CARE",
    welcomeText: "Let’s make it easier to share what you want your doctor to know.",
    start: "Start",
    privacy: "Your choices matter",
    consentTitle: "Before we begin",
    consentText: "This prototype can collect symptom details you choose to share. Camera use is optional and starts only if you ask for it. Camera video stays on this device and is never uploaded or saved.",
    consentCheck: "I understand and choose to continue with this prototype.",
    decline: "I do not want to continue",
    consentStart: "Continue with manual input",
    intakeTitle: "Tell your doctor",
    intakeText: "Choose a symptom or answer a simple question. Every item starts unconfirmed.",
    chooseSymptom: "What would you like to share?",
    symptomHelp: "Choose a visual option. You can correct or remove it before sharing.",
    details: "Add a detail (optional)",
    savedDetails: "Your suggestions",
    confirm: "Confirm",
    correct: "Correct",
    remove: "Remove",
    review: "Review information",
    reviewTitle: "Check your information",
    confirmed: "Confirmed by you",
    unconfirmed: "Not confirmed",
    unanswered: "Unanswered",
    finalConfirm: "I have reviewed this information",
    submit: "Share with my doctor",
    waiting: "Your information",
    sentTitle: "Your update is ready",
    sentText: "The doctor can review the confirmed details when they are synchronized. No diagnosis has been made.",
    instructions: "Instructions from your care team",
    understood: "Understood",
    repeat: "Please repeat",
    camera: "Try experimental sign recognition",
    cameraLocal: "Experimental prototype · processed in this browser only · manual input always works",
    retry: "Try again",
    addManual: "Add this as an unconfirmed suggestion",
    noSuggestions: "No items yet",
    noSuggestionsText: "Choose a symptom or add a detail above. You can also leave every question unanswered.",
    back: "Back",
    disconnect: "Camera could not start",
    processing: "Recognition is loading",
    candidate: "Suggestion — please review",
    disconnected: "Offline. Your confirmed structured updates are saved on this device and will sync when reconnected.",
    modelCaution: "The recognition model uses synthetic training data and is not ISL-expert or clinically validated.",
  },
  hi: {
    welcome: "SIGNAL CARE में आपका स्वागत है",
    welcomeText: "डॉक्टर को अपनी बात बताना अब आसान बनाएं।",
    start: "शुरू करें",
    privacy: "आपकी पसंद महत्वपूर्ण है",
    consentTitle: "शुरू करने से पहले",
    consentText: "यह प्रोटोटाइप आपके चुने हुए लक्षणों की जानकारी ले सकता है। कैमरा वैकल्पिक है और केवल आपके कहने पर शुरू होगा। वीडियो इसी डिवाइस पर रहता है; इसे अपलोड या सेव नहीं किया जाता।",
    consentCheck: "मैं समझता/समझती हूँ और इस प्रोटोटाइप को जारी रखना चाहता/चाहती हूँ।",
    decline: "मैं जारी नहीं रखना चाहता/चाहती",
    consentStart: "मैनुअल जानकारी जारी रखें",
    intakeTitle: "डॉक्टर को बताएं",
    intakeText: "लक्षण चुनें या एक आसान सवाल का जवाब दें। हर जानकारी पहले अपुष्ट रहती है।",
    chooseSymptom: "आप क्या साझा करना चाहेंगे?",
    symptomHelp: "एक विकल्प चुनें। साझा करने से पहले आप उसे सुधार या हटा सकते हैं।",
    details: "विवरण जोड़ें (वैकल्पिक)",
    savedDetails: "आपके सुझाव",
    confirm: "पुष्टि करें",
    correct: "सुधारें",
    remove: "हटाएं",
    review: "जानकारी देखें",
    reviewTitle: "अपनी जानकारी जांचें",
    confirmed: "आपने पुष्टि की",
    unconfirmed: "पुष्टि नहीं की",
    unanswered: "अनुत्तरित",
    finalConfirm: "मैंने यह जानकारी देख ली है",
    submit: "डॉक्टर के साथ साझा करें",
    waiting: "आपकी जानकारी",
    sentTitle: "आपकी जानकारी तैयार है",
    sentText: "सिंक होने पर डॉक्टर आपकी पुष्टि की गई जानकारी देख सकते हैं। कोई निदान नहीं किया गया है।",
    instructions: "आपकी देखभाल टीम के निर्देश",
    understood: "समझ गया/गई",
    repeat: "कृपया दोहराएं",
    camera: "प्रायोगिक संकेत पहचान आज़माएं",
    cameraLocal: "प्रोटोटाइप · केवल इसी ब्राउज़र में प्रोसेस होता है · मैनुअल विकल्प हमेशा उपलब्ध",
    retry: "फिर प्रयास करें",
    addManual: "इसे अपुष्ट सुझाव के रूप में जोड़ें",
    noSuggestions: "अभी कोई जानकारी नहीं",
    noSuggestionsText: "ऊपर लक्षण चुनें या विवरण जोड़ें। सभी सवाल छोड़ना भी ठीक है।",
    back: "वापस",
    disconnect: "कैमरा शुरू नहीं हो सका",
    processing: "पहचान लोड हो रही है",
    candidate: "सुझाव — कृपया जांचें",
    disconnected: "ऑफ़लाइन। आपकी संरचित जानकारी इस डिवाइस पर सेव है और कनेक्शन लौटने पर सिंक होगी।",
    modelCaution: "पहचान मॉडल सिंथेटिक डेटा से प्रशिक्षित है; ISL विशेषज्ञ या चिकित्सकीय सत्यापन नहीं हुआ है।",
  },
} as const;

function makeId(): string {
  return crypto.randomUUID();
}

function materializeSlotMap(
  existing: ClinicalSlot[],
  events: CareEvent[],
  sessionId: string,
): ClinicalSlot[] {
  const slots = new Map(existing.map((slot) => [slot.id, slot]));
  for (const event of events) {
    const payload = event.payload;
    if (event.type === "slot.removed" && typeof payload.slotId === "string") {
      slots.delete(payload.slotId);
      continue;
    }
    if (["slot.proposed", "slot.confirmed", "slot.corrected"].includes(event.type)) {
      const slot = payload.slot as ClinicalSlot | undefined;
      if (slot?.id) slots.set(slot.id, { ...slot, sessionId });
    }
  }
  return Array.from(slots.values()).sort((a, b) => a.ts.localeCompare(b.ts));
}

export function PatientKiosk() {
  const { step = "welcome" } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [language, setLanguage] = useState<"en" | "hi">(
    sessionStorage.getItem("signalcare.language") === "hi" ? "hi" : "en",
  );
  const text = COPY[language];
  const [sessionId, setSessionId] = useState<string | null>(() => sessionStorage.getItem(SESSION_KEY));
  const [session, setSession] = useState<CareSession | null>(null);
  const [slots, setSlots] = useState<ClinicalSlot[]>([]);
  const [cards, setCards] = useState<InstructionCard[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [consent, setConsent] = useState(false);
  const [symptomChoice, setSymptomChoice] = useState("");
  const [detailName, setDetailName] = useState("location");
  const [detailValue, setDetailValue] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingValue, setEditingValue] = useState("");
  const [finalReviewConfirmed, setFinalReviewConfirmed] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraBusy, setCameraBusy] = useState(false);
  const [recognitionState, setRecognitionState] = useState("idle");
  const [quality, setQuality] = useState<QualityHint>("hands_out_of_frame");
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [decision, setDecision] = useState<Decision>("retry");
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recognizerRef = useRef<SignalCareRecognizer | null>(null);
  const cameraAttempt = useRef<symbol | null>(null);
  const { online, pending, syncError } = useConnectivity("patient");
  const connectSocket = ["intake", "review", "waiting", "instructions"].includes(step);

  const reloadData = useCallback(async () => {
    if (!sessionId) return;
    try {
      const [sessionResponse, slotResponse, localEvents] = await Promise.all([
        api.getSession(sessionId, "patient"),
        api.listSlots(sessionId, "patient"),
        queuedEvents(sessionId),
      ]);
      setSession(sessionResponse);
      setSlots(materializeSlotMap(slotResponse.slots, localEvents, sessionId));
      setError("");
    } catch (loadError) {
      if (loadError instanceof ApiError && loadError.status === 0) {
        try {
          setSlots(materializeSlotMap([], await queuedEvents(sessionId), sessionId));
        } catch (queueError) {
          setError(queueError instanceof Error ? queueError.message : "Could not load saved details.");
        }
      } else {
        setError(loadError instanceof Error ? loadError.message : "Could not load this session.");
      }
    }
  }, [sessionId]);

  const reloadCards = useCallback(async () => {
    if (!sessionId) return;
    try {
      const result = await api.listInstructions(sessionId, "patient");
      setCards(result.cards.filter((card) => card.doctorApproved));
    } catch (loadError) {
      if (!(loadError instanceof ApiError && loadError.status === 0)) {
        setError(loadError instanceof Error ? loadError.message : "Could not load instructions.");
      }
    }
  }, [sessionId]);

  const onSessionEvent = useCallback((event: CareEvent) => {
    if (event.type.startsWith("slot.")) void reloadData();
    if (event.type === "instruction.delivered") void reloadCards();
  }, [reloadCards, reloadData]);
  const { status: socketStatus } = useSessionSocket(connectSocket ? sessionId : null, onSessionEvent);

  useEffect(() => {
    sessionStorage.setItem("signalcare.language", language);
  }, [language]);

  useEffect(() => {
    if (sessionId && connectSocket) {
      void reloadData();
      void reloadCards();
    }
  }, [connectSocket, reloadCards, reloadData, sessionId]);

  const releaseCamera = useCallback(() => {
    cameraAttempt.current = null;
    recognizerRef.current?.stop();
    recognizerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
  }, []);

  useEffect(() => {
    if (step !== "intake") {
      setCameraActive(false);
      setCameraBusy(false);
      setCandidates([]);
      setDecision("retry");
    }
    return releaseCamera;
  }, [releaseCamera, step]);

  async function beginSession() {
    if (!consent) return;
    setLoading(true);
    setError("");
    try {
      const created = await api.createSession("patient", false);
      await api.setConsent(created.id, true);
      sessionStorage.setItem(SESSION_KEY, created.id);
      setSessionId(created.id);
      setSession(created);
      setSlots([]);
      navigate("/patient/intake");
    } catch (startError) {
      setError(startError instanceof Error ? startError.message : "Could not start a session. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  async function beginPatientAccess() {
    if (isDemoMode) {
      navigate("/patient/consent");
      return;
    }
    if (!getAuthToken()) {
      navigate("/patient/login");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const currentUser = await api.currentUser();
      if (currentUser.role !== "patient") {
        setError("This account cannot access the patient kiosk. Sign in with a patient account.");
        return;
      }
      navigate("/patient/consent");
    } catch (accessError) {
      setError(accessError instanceof Error ? accessError.message : "Could not verify your account.");
    } finally {
      setLoading(false);
    }
  }

  async function saveEvent(type: string, payload: Record<string, unknown>) {
    if (!sessionId) {
      setError("Start a session before adding information.");
      return false;
    }
    setError("");
    try {
      const result = await enqueueEvent(sessionId, type, payload, "patient");
      if (type === "slot.removed" && typeof payload.slotId === "string") {
        setSlots((current) => current.filter((slot) => slot.id !== payload.slotId));
      } else {
        const slot = payload.slot as ClinicalSlot | undefined;
        if (slot) {
          setSlots((current) => materializeSlotMap(current, [{
            sessionId,
            seq: result.event.seq,
            ts: result.event.ts,
            type,
            payload: result.event.payload,
          }], sessionId));
        }
      }
      if (result.syncError) setError(result.syncError);
      else if (result.pending > 0) setError(text.disconnected);
      return true;
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Could not save this update.");
      return false;
    }
  }

  async function createSuggestion(name: string, value: string, source: "sign" | "tap", confidence: number) {
    const slot: ClinicalSlot = {
      id: makeId(),
      sessionId: sessionId ?? "",
      name,
      value,
      source,
      confidence,
      confirmed: false,
      ts: new Date().toISOString(),
    };
    if (await saveEvent("slot.proposed", { slot })) {
      setSymptomChoice("");
      setDetailValue("");
    }
  }

  async function confirmSlot(slot: ClinicalSlot) {
    await saveEvent("slot.confirmed", { slot: { ...slot, confirmed: true } });
  }

  async function correctSlot(slot: ClinicalSlot) {
    if (!editingValue.trim()) return;
    const corrected: ClinicalSlot = {
      ...slot,
      value: editingValue.trim(),
      source: "tap",
      confidence: 1,
      confirmed: true,
      ts: new Date().toISOString(),
    };
    if (await saveEvent("slot.corrected", { slot: corrected })) {
      setEditingId(null);
      setEditingValue("");
    }
  }

  async function removeSlot(slotId: string) {
    await saveEvent("slot.removed", { slotId });
  }

  async function finalizeIntake() {
    const result = await saveEvent("intake.finalized", {
      confirmedSlotIds: slots.filter((slot) => slot.confirmed).map((slot) => slot.id),
      unconfirmedSlotIds: slots.filter((slot) => !slot.confirmed).map((slot) => slot.id),
    });
    if (result) {
      if (online) {
        try {
          await api.evaluateRules(sessionId!, "patient");
        } catch (evaluateError) {
          if (!(evaluateError instanceof ApiError && evaluateError.status === 0)) {
            setError(evaluateError instanceof Error ? evaluateError.message : "Could not evaluate draft rules.");
            return;
          }
        }
      }
      navigate("/patient/waiting");
    }
  }

  async function startRecognition() {
    const video = videoRef.current;
    if (!video || cameraAttempt.current) return;
    const attempt = Symbol();
    cameraAttempt.current = attempt;
    setCameraBusy(true);
    setCameraError("");
    setRecognitionState(text.processing);
    try {
      const { SignalCareRecognizer } = await import("@signalcare/recognition");
      if (cameraAttempt.current !== attempt) return;
      const media = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      if (cameraAttempt.current !== attempt) {
        media.getTracks().forEach((track) => track.stop());
        return;
      }
      streamRef.current = media;
      video.srcObject = media;
      await video.play();
      if (cameraAttempt.current !== attempt) return;
      const recognizer = new SignalCareRecognizer({
        modelUrl: "/models/sign_classifier_pruned_int8.onnx",
        landmarkOptions: { delegate: "CPU" },
      });
      recognizer.onQuality((hint) => {
        if (cameraAttempt.current !== attempt) return;
        setQuality(hint);
        setRecognitionState(hint === "ok" ? "Ready for a sign" : hint === "too_dark" ? "More light is needed" : "Keep a hand in view");
      });
      recognizer.onCandidates((top3, nextDecision) => {
        if (cameraAttempt.current !== attempt) return;
        setCandidates(top3.slice(0, nextDecision === "single" ? 1 : 2)
          .filter(({ sign }) => sign !== "NO-SIGN" && sign !== "UNKNOWN"));
        setDecision(nextDecision);
        setRecognitionState(nextDecision === "retry" ? "No clear suggestion. Try again or use tap input." : text.candidate);
      });
      recognizerRef.current = recognizer;
      try {
        await recognizer.start(video);
      } finally {
        if (cameraAttempt.current !== attempt) recognizer.stop();
      }
      if (cameraAttempt.current !== attempt) return;
      setCameraActive(true);
      setCameraBusy(false);
    } catch (recognitionError) {
      if (cameraAttempt.current !== attempt) return;
      setCameraError(recognitionError instanceof Error ? recognitionError.message : text.disconnect);
      stopRecognition();
    }
  }

  function stopRecognition() {
    releaseCamera();
    setCameraActive(false);
    setCameraBusy(false);
    setDecision("retry");
    setRecognitionState("Recognition stopped. Tap input remains available.");
    setCandidates([]);
  }

  async function acknowledge(card: InstructionCard, status: "understood" | "repeat") {
    try {
      await api.acknowledgeInstruction(sessionId!, card.id, status);
      const result = await enqueueEvent(sessionId!, "instruction.acknowledged", {
        cardId: card.id,
        status,
        acknowledgedAt: new Date().toISOString(),
      }, "patient");
      await reloadCards();
      if (result.syncError) setError(result.syncError);
    } catch (ackError) {
      setError(ackError instanceof Error ? ackError.message : "Could not send your acknowledgement.");
    }
  }

  const confirmedSlots = useMemo(() => slots.filter((slot) => slot.confirmed), [slots]);
  const unconfirmedSlots = useMemo(() => slots.filter((slot) => !slot.confirmed), [slots]);

  if (step === "login") {
    const authReason = (location.state as { authReason?: string } | null)?.authReason;
    return (
      <div className="login-page">
        <header className="simple-topbar"><Brand /><Link className="text-link" to="/patient">Back to welcome</Link></header>
        <main className="login-card panel">
          <div className="doctor-login-icon"><LockKeyhole size={24} /></div>
          <AuthForm
            role="patient"
            authReason={authReason}
            onAuthenticated={() => navigate("/patient/consent", { replace: true })}
          />
        </main>
        <footer className="login-footer"><Link to="/about">Prototype limitations and privacy</Link><span>Not validated for clinical use</span></footer>
      </div>
    );
  }

  if (step !== "welcome" && !isDemoMode && !getAuthToken()) {
    return <Navigate to="/patient/login" replace />;
  }

  if (step === "welcome") {
    return (
      <div className="kiosk-page kiosk-page--welcome">
        <KioskHeader online={online} pending={pending} syncError={syncError} language={language} setLanguage={setLanguage} />
        <main className="kiosk-welcome">
          <div className="welcome-icon"><Heart size={30} /></div>
          <span className="eyebrow">A PATIENT-LED PROTOTYPE</span>
          <h1>{text.welcome}</h1>
          <p>{text.welcomeText}</p>
          <div className="welcome-privacy"><ShieldCheck size={19} /><div><b>{text.privacy}</b><span>Camera use is optional. Manual input is always available.</span></div></div>
          {error && <Notice tone="critical">{error}</Notice>}
          <button className="button button--primary button--large kiosk-start" disabled={loading} onClick={() => void beginPatientAccess()}>
            {loading ? <LoaderCircle className="spin" size={18} /> : null}{text.start}<ArrowRight size={20} />
          </button>
          {error && <button className="button button--quiet" onClick={() => navigate("/patient/login")}>Sign in with a different account</button>}
          <DemoNotice />
          <p className="kiosk-disclaimer">Prototype only. Not validated for clinical use.</p>
        </main>
      </div>
    );
  }

  if (step === "consent") {
    return (
      <div className="kiosk-page">
        <KioskHeader online={online} pending={pending} syncError={syncError} language={language} setLanguage={setLanguage} />
        <main className="kiosk-step-shell">
          <button className="button button--quiet" onClick={() => navigate("/patient")}><ArrowLeft size={17} /> {text.back}</button>
          <section className="kiosk-consent panel">
            <div className="kiosk-step-icon"><LockKeyhole size={23} /></div>
            <span className="eyebrow">STEP 1 OF 3</span>
            <h1>{text.consentTitle}</h1>
            <p>{text.consentText}</p>
            <div className="camera-note"><Camera size={19} /><div><b>Camera is optional</b><span>You’ll be asked again before it starts. You can skip it and use touch controls.</span></div></div>
            <label className="consent-check">
              <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
              <span>{text.consentCheck}</span>
            </label>
            {error && <Notice tone="critical">{error}</Notice>}
            <div className="kiosk-consent-actions">
              <button className="button button--primary button--large" disabled={!consent || loading} onClick={() => void beginSession()}>
                {loading ? <LoaderCircle className="spin" size={18} /> : null}{text.consentStart}<ArrowRight size={18} />
              </button>
              <button className="button button--quiet" onClick={() => navigate("/")}>{text.decline}</button>
            </div>
            <p className="kiosk-disclaimer">Synthetic demo only · Not for real patient care</p>
          </section>
        </main>
      </div>
    );
  }

  if (!sessionId) return <Navigate to="/patient" replace />;

  return (
    <div className="kiosk-page">
      <KioskHeader online={online} pending={pending} syncError={syncError} language={language} setLanguage={setLanguage} />
      <main className="kiosk-main container">
        <div className="kiosk-topline">
          <button className="button button--quiet" onClick={() => navigate(step === "intake" ? "/patient/consent" : "/patient/intake")}><ArrowLeft size={17} /> {text.back}</button>
          <div className="kiosk-progress" aria-label="Patient intake progress">
            {["intake", "review", "waiting"].map((item, index) => (
              <span className={item === step ? "current" : ["intake", "review", "waiting"].indexOf(step) > index ? "complete" : ""} key={item}>
                <i>{["intake", "review", "waiting"].indexOf(step) > index ? <Check size={12} /> : index + 1}</i>{item === "intake" ? "Share" : item === "review" ? "Review" : "Wait"}
              </span>
            ))}
          </div>
          <ConnectionStatus status={socketStatus} />
        </div>

        {error && <Notice tone={error.includes("Offline") || error.includes("offline") ? "warning" : "critical"}>{error}</Notice>}
        {syncError && <Notice tone="warning">{syncError}</Notice>}

        {step === "intake" && (
          <>
            <div className="kiosk-heading">
              <span className="eyebrow">STEP 2 OF 3 · YOUR WORDS, YOUR CHOICE</span>
              <h1>{text.intakeTitle}</h1><p>{text.intakeText}</p>
            </div>
            <div className="kiosk-grid">
              <section className="kiosk-input-panel panel">
                <div className="panel-title"><span className="kiosk-step-icon"><Hand size={21} /></span><div><h2>{text.chooseSymptom}</h2><p>{text.symptomHelp}</p></div></div>
                <div className="symptom-picker">
                  {Object.entries(LABELS).map(([key, label]) => (
                    <button
                      type="button"
                      className={`symptom-option${symptomChoice === key ? " selected" : ""}`}
                      onClick={() => setSymptomChoice(key)}
                      key={key}
                    >
                      <span className="symptom-option-icon">{key === "HELP" ? <CircleHelp size={20} /> : key === "PAIN" ? <Heart size={20} /> : <MessageCircle size={20} />}</span>
                      <span>{label[language]}</span>
                      {symptomChoice === key && <CheckCircle2 size={17} className="selected-check" />}
                    </button>
                  ))}
                </div>
                {symptomChoice === "OTHER" && (
                  <label className="field-label">Tell us in your own words
                    <input className="text-input" value={detailValue} onChange={(event) => setDetailValue(event.target.value)} maxLength={240} placeholder="Optional" />
                  </label>
                )}
                <button
                  type="button"
                  className="button button--primary button--wide"
                  disabled={!symptomChoice || (symptomChoice === "OTHER" && !detailValue.trim())}
                  onClick={() => void createSuggestion("symptom", symptomChoice === "OTHER" ? detailValue.trim() : symptomChoice, "tap", 1)}
                >{text.addManual}<ArrowRight size={17} /></button>

                <div className="panel-divider" />
                <h3 className="subsection-title">{text.details}</h3>
                <div className="detail-entry">
                  <label className="field-label">Detail type
                    <select className="text-input" value={detailName} onChange={(event) => setDetailName(event.target.value)}>
                      <option value="location">Location</option>
                      <option value="severity">Severity (1–5)</option>
                      <option value="duration">Duration</option>
                      <option value="associated_symptom">Another symptom</option>
                      <option value="history">Relevant history</option>
                      <option value="allergy">Allergy</option>
                    </select>
                  </label>
                  <label className="field-label">Your answer
                    {detailName === "location" ? (
                      <select className="text-input" value={detailValue} onChange={(event) => setDetailValue(event.target.value)}>
                        <option value="">Choose if you want</option><option value="chest">Chest</option><option value="stomach">Stomach</option><option value="head">Head</option><option value="back">Back</option><option value="other">Another place</option>
                      </select>
                    ) : detailName === "severity" ? (
                      <select className="text-input" value={detailValue} onChange={(event) => setDetailValue(event.target.value)}>
                        <option value="">Choose a number</option>{[1, 2, 3, 4, 5].map((n) => <option value={n} key={n}>{n}</option>)}
                      </select>
                    ) : (
                      <input className="text-input" value={detailValue} onChange={(event) => setDetailValue(event.target.value)} maxLength={240} placeholder="Leave blank if unanswered" />
                    )}
                  </label>
                  <button className="button button--secondary button--wide" disabled={!detailValue.trim()} onClick={() => void createSuggestion(detailName, detailValue.trim(), "tap", 1)}>Add this answer <ArrowRight size={16} /></button>
                </div>
              </section>

              <section className="recognition-panel panel">
                <div className="panel-title"><span className="kiosk-step-icon"><Camera size={21} /></span><div><h2>Optional sign recognition</h2><p>{text.cameraLocal}</p></div></div>
                <div hidden={!cameraActive}>
                  <video ref={videoRef} className="camera-video" autoPlay muted playsInline aria-label="Your camera preview, processed on this device" />
                </div>
                {!cameraActive ? (
                  <div className="recognition-off">
                    <div className="camera-placeholder"><Camera size={30} /><span>Camera is off</span></div>
                    {cameraError && <Notice tone="warning">{cameraError}</Notice>}
                    <button className="button button--secondary button--wide" onClick={() => void startRecognition()} disabled={cameraBusy}>
                      {cameraBusy ? <LoaderCircle className="spin" size={17} /> : <Camera size={17} />}{text.camera}
                    </button>
                    <p className="privacy-caption"><LockKeyhole size={14} /> Video is processed locally and never sent to the server.</p>
                  </div>
                ) : (
                  <div className="recognition-live">
                    <div className="recognition-state" role="status"><span className={`quality-dot quality-dot--${quality}`} />{recognitionState}</div>
                    <p className="privacy-caption"><LockKeyhole size={14} /> No video is uploaded or saved.</p>
                    {candidates.length > 0 && decision !== "retry" && (
                      <div className="candidate-list">
                        <b>{text.candidate}</b>
                        {candidates.map((candidate) => (
                          <button key={candidate.sign} className="candidate-choice" onClick={() => void createSuggestion("symptom", candidate.sign, "sign", candidate.p)}>
                            <span>{LABELS[candidate.sign]?.[language] ?? candidate.sign}</span><small>{Math.round(candidate.p * 100)}% model confidence · experimental</small><ArrowRight size={16} />
                          </button>
                        ))}
                      </div>
                    )}
                    {decision === "retry" && <button className="button button--secondary button--wide" onClick={() => { setCandidates([]); setRecognitionState("Ready for another sign"); }}><RotateCcw size={16} />{text.retry}</button>}
                    <button className="button button--quiet button--wide" onClick={stopRecognition}>Stop camera</button>
                    <Notice tone="warning">{text.modelCaution}</Notice>
                  </div>
                )}
              </section>
            </div>

            <section className="suggestion-list panel">
              <div className="panel-title panel-title--between"><div><span className="eyebrow">YOUR CONTROL</span><h2>{text.savedDetails}</h2></div><StatusTag tone="blue">{confirmedSlots.length} confirmed</StatusTag></div>
              {slots.length === 0 ? (
                <EmptyState title={text.noSuggestions}>{text.noSuggestionsText}</EmptyState>
              ) : (
                <div className="suggestion-rows">
                  {slots.map((slot) => (
                    <article className={`suggestion-row${slot.confirmed ? " suggestion-row--confirmed" : ""}`} key={slot.id}>
                      <div className="suggestion-symbol">{slot.name === "symptom" ? <Heart size={18} /> : <MessageCircle size={18} />}</div>
                      <div className="suggestion-content">
                        <div className="suggestion-main"><strong>{slot.name === "symptom" ? (LABELS[String(slot.value)]?.[language] ?? String(slot.value)) : fieldLabel(slot.name)}</strong><StatusTag tone={slot.confirmed ? "green" : "amber"}>{slot.confirmed ? text.confirmed : text.unconfirmed}</StatusTag></div>
                        <span className="suggestion-provenance">{slot.source === "sign" ? "Sign suggestion · Patient review required" : "Tap input"}{slot.source === "sign" ? ` · ${Math.round(slot.confidence * 100)}% model confidence` : ""}</span>
                        {editingId === slot.id && (
                          <div className="correction-controls"><input className="text-input" value={editingValue} onChange={(event) => setEditingValue(event.target.value)} aria-label="Correct this detail" /><button className="button button--small button--primary" onClick={() => void correctSlot(slot)}>Confirm correction</button><button className="button button--small button--quiet" onClick={() => setEditingId(null)}>Cancel</button></div>
                        )}
                      </div>
                      <div className="suggestion-actions">
                        {!slot.confirmed && <button className="button button--small button--primary" onClick={() => void confirmSlot(slot)}><Check size={15} />{text.confirm}</button>}
                        <button className="icon-button" aria-label={`${text.correct} ${String(slot.value)}`} onClick={() => { setEditingId(slot.id); setEditingValue(String(slot.value)); }}><RotateCcw size={16} /></button>
                        <button className="icon-button icon-button--danger" aria-label={`${text.remove} ${String(slot.value)}`} onClick={() => void removeSlot(slot.id)}><Trash2 size={16} /></button>
                      </div>
                    </article>
                  ))}
                </div>
              )}
              <div className="suggestion-footer">
                <span>{text.unanswered}: location, severity, duration and history may be left blank.</span>
                <button className="button button--primary" onClick={() => navigate("/patient/review")}>{text.review}<ArrowRight size={17} /></button>
              </div>
            </section>
          </>
        )}

        {step === "review" && (
          <section className="patient-review panel">
            <div className="kiosk-heading kiosk-heading--compact"><span className="eyebrow">STEP 3 OF 3 · FINAL REVIEW</span><h1>{text.reviewTitle}</h1><p>Only items you confirm appear in the confirmed summary.</p></div>
            <div className="review-grid">
              <ReviewColumn title={text.confirmed} tone="green" slots={confirmedSlots} language={language} />
              <ReviewColumn title={text.unconfirmed} tone="amber" slots={unconfirmedSlots} language={language} />
            </div>
            {slots.length === 0 && <Notice tone="info">You have not added any information. You can still submit an empty intake or go back to add details.</Notice>}
            <div className="final-review-check">
              <label className="consent-check"><input type="checkbox" checked={finalReviewConfirmed} onChange={(event) => setFinalReviewConfirmed(event.target.checked)} /><span>{text.finalConfirm}</span></label>
              <span className="kiosk-disclaimer">Unconfirmed suggestions remain clearly marked and are excluded from confirmed clinical facts.</span>
            </div>
            <div className="review-actions">
              <button className="button button--secondary button--large" onClick={() => navigate("/patient/intake")}><ArrowLeft size={17} />{text.back}</button>
              <button className="button button--primary button--large" disabled={!finalReviewConfirmed || loading} onClick={() => { setLoading(true); void finalizeIntake().finally(() => setLoading(false)); }}>
                {loading ? <LoaderCircle className="spin" size={17} /> : null}{text.submit}<ArrowRight size={17} />
              </button>
            </div>
          </section>
        )}

        {step === "waiting" && (
          <section className="waiting-panel panel">
            <div className="waiting-illustration"><CheckCircle2 size={44} /></div>
            <span className="eyebrow">PATIENT INTAKE</span>
            <h1>{text.sentTitle}</h1>
            <p>{pending > 0 ? text.disconnected : text.sentText}</p>
            <div className="waiting-summary">
              <span><CheckCircle2 size={16} />{confirmedSlots.length} details confirmed</span>
              <span><CircleHelp size={16} />{unconfirmedSlots.length} not confirmed</span>
              {session && <span><span className="session-id-short">Session</span>{session.id.slice(0, 8)}</span>}
            </div>
            <div className="waiting-controls">
              <ConnectionStatus status={socketStatus} />
              <NetworkStatus online={online} pending={pending} syncError={syncError} />
            </div>
            {cards.length > 0 && <div className="patient-instructions-link"><h2>{text.instructions}</h2><Link className="button button--primary" to="/patient/instructions">View instructions <ArrowRight size={16} /></Link></div>}
            <Link to="/" className="text-link">Return to home</Link>
          </section>
        )}

        {step === "instructions" && (
          <section className="patient-instructions panel">
            <div className="kiosk-heading kiosk-heading--compact"><span className="eyebrow">DOCTOR-APPROVED</span><h1>{text.instructions}</h1><p>These cards were approved by your doctor. Choose “Repeat” if you would like to see or review them again.</p></div>
            {cards.length === 0 ? (
              <EmptyState title="No approved instructions yet">Your care team has not sent an approved card to this session.</EmptyState>
            ) : cards.map((card) => (
              <article className="patient-card" key={card.id}>
                <div className="patient-card-icon"><MessageCircle size={24} /></div>
                <div><StatusTag tone="green">Doctor approved</StatusTag><h2>{formatCard(card)}</h2><p>{String(card.params.text ?? card.sourceSpan)}</p></div>
                <div className="patient-card-actions">
                  <button className="button button--primary button--large" onClick={() => void acknowledge(card, "understood")}><CheckCircle2 size={20} />{text.understood}</button>
                  <button className="button button--secondary button--large" onClick={() => void acknowledge(card, "repeat")}><RotateCcw size={20} />{text.repeat}</button>
                </div>
                {card.acknowledgementStatus && <p className="ack-status" role="status">{card.acknowledgementStatus === "understood" ? "Acknowledged as understood" : "Repeat requested"}</p>}
              </article>
            ))}
            <button className="button button--secondary" onClick={() => navigate("/patient/waiting")}><ArrowLeft size={16} />{text.back}</button>
          </section>
        )}
      </main>
      <footer className="kiosk-footer"><span><ShieldCheck size={14} /> Patient-controlled · Camera optional · Not for clinical use</span><Link to="/about">About this prototype</Link></footer>
    </div>
  );
}

function KioskHeader({
  online,
  pending,
  syncError,
  language,
  setLanguage,
}: {
  online: boolean;
  pending: number;
  syncError: string;
  language: "en" | "hi";
  setLanguage: (language: "en" | "hi") => void;
}) {
  return (
    <header className="kiosk-header">
      <Brand />
      <div className="kiosk-header-right">
        <NetworkStatus online={online} pending={pending} syncError={syncError} />
        <label className="language-select"><span className="sr-only">Interface language</span><Volume2 size={15} /><select value={language} onChange={(event) => setLanguage(event.target.value as "en" | "hi")}><option value="en">English</option><option value="hi">हिन्दी</option></select></label>
      </div>
    </header>
  );
}

function ReviewColumn({
  title,
  tone,
  slots,
  language,
}: {
  title: string;
  tone: "green" | "amber";
  slots: ClinicalSlot[];
  language: "en" | "hi";
}) {
  return (
    <section className="review-column">
      <div className="review-column-title"><StatusTag tone={tone}>{title}</StatusTag><span>{slots.length}</span></div>
      {slots.length === 0 ? <p className="review-empty">Nothing in this section.</p> : slots.map((slot) => (
        <div className="review-item" key={slot.id}>
          <strong>{slot.name === "symptom" ? (LABELS[String(slot.value)]?.[language] ?? String(slot.value)) : fieldLabel(slot.name)}</strong>
          {slot.name !== "symptom" && <span>{String(slot.value)}</span>}
          <small>{slot.source === "sign" ? "Sign suggestion" : "Tap input"}{slot.source === "sign" ? ` · ${Math.round(slot.confidence * 100)}%` : ""}</small>
        </div>
      ))}
    </section>
  );
}

function fieldLabel(name: string): string {
  return ({
    location: "Location",
    severity: "Severity",
    duration: "Duration",
    associated_symptom: "Associated symptom",
    history: "Relevant history",
    allergy: "Allergy",
    medication: "Medication",
    symptom: "Symptom",
  } as Record<string, string>)[name] ?? name;
}

function formatCard(card: InstructionCard): string {
  if (card.type === "MEDICATION") return "Medication instruction";
  if (card.type === "FOLLOW_UP") return "Follow-up";
  return card.type.replaceAll("_", " ").toLowerCase().replace(/^\w/, (letter) => letter.toUpperCase());
}

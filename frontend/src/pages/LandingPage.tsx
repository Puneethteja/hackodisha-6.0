import {
  ArrowDownRight,
  ArrowRight,
  AudioLines,
  CheckCircle2,
  CircleHelp,
  ClipboardCheck,
  HeartHandshake,
  LockKeyhole,
  MessageSquareText,
  ScanFace,
  ShieldCheck,
  Stethoscope,
  Volume2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Brand, DemoNotice } from "../components/ui";

const steps = [
  { number: "01", title: "Start with consent", copy: "The patient chooses whether to continue and can use the kiosk without a camera." },
  { number: "02", title: "Communicate visually", copy: "Use available sign recognition or clear tap-first controls. Manual input is always available." },
  { number: "03", title: "Review and confirm", copy: "The patient checks each suggestion. Unconfirmed items stay out of the confirmed report." },
  { number: "04", title: "Share with the doctor", copy: "A structured intake summary, captions and approved instruction cards support the conversation." },
];

const capabilities = [
  { icon: ScanFace, title: "Visual patient intake", copy: "An uncluttered, tablet-friendly flow with manual controls available at every step." },
  { icon: CheckCircle2, title: "Patient-confirmed symptoms", copy: "Suggestions are not treated as facts unless the patient explicitly confirms them." },
  { icon: ClipboardCheck, title: "Structured clinical reports", copy: "Confirmed details and communication provenance are organized for clinician review." },
  { icon: MessageSquareText, title: "Visual doctor instructions", copy: "Drafted cards are validated and require explicit doctor approval before delivery." },
];

function ProductPreview() {
  return (
    <div className="hero-visual" aria-label="Illustration of the patient kiosk and doctor workspace">
      <div className="preview-glow" />
      <div className="preview-window">
        <div className="preview-topbar">
          <div className="preview-brand"><span className="brand-mark brand-mark--small">S</span> SIGNAL CARE</div>
          <span className="preview-demo"><i /> DEMO SESSION</span>
        </div>
        <div className="preview-body">
          <div className="preview-kiosk">
            <div className="preview-label">PATIENT KIOSK</div>
            <h3>How can we help?</h3>
            <p>Choose what you would like to tell your doctor.</p>
            <div className="preview-symptom">
              <span className="symptom-symbol">✳</span>
              <div><small>SYMPTOM SUGGESTION</small><strong>Pain</strong></div>
              <span className="preview-check"><CheckCircle2 size={17} /></span>
            </div>
            <div className="preview-confirm"><CheckCircle2 size={15} /> Patient confirmed</div>
            <div className="preview-controls"><span>Try again</span><strong>Confirm detail <ArrowRight size={13} /></strong></div>
          </div>
          <div className="preview-report">
            <div className="preview-report-head">
              <div><span className="preview-label">DOCTOR VIEW</span><h3>Intake summary</h3></div>
              <span className="report-state">For review</span>
            </div>
            <div className="preview-report-row"><span>Communication</span><b>Tap input</b></div>
            <div className="preview-report-row"><span>Patient-confirmed</span><b>2 details</b></div>
            <div className="preview-report-row"><span>Unanswered</span><b>1 question</b></div>
            <div className="preview-transcript"><AudioLines size={17} /><span>Captions support a two-way conversation</span></div>
            <div className="preview-footer"><span><span className="status-dot" /> Connected</span><span>Not a diagnosis</span></div>
          </div>
        </div>
      </div>
      <div className="hero-float hero-float--left"><ShieldCheck size={18} /><span>Confirmation comes first</span></div>
      <div className="hero-float hero-float--right"><Volume2 size={18} /><span>Clear visual communication</span></div>
    </div>
  );
}

export function LandingPage() {
  return (
    <div className="landing-page">
      <header className="public-nav">
        <div className="container public-nav-inner">
          <Brand />
          <nav aria-label="Main navigation">
            <a href="#how-it-works">How it works</a>
            <a href="#patients">For patients</a>
            <a href="#doctors">For doctors</a>
            <Link to="/about">About</Link>
          </nav>
          <div className="nav-actions">
            <Link className="nav-doctor-link" to="/doctor/login">Doctor workspace</Link>
            <Link className="button button--primary button--small" to="/patient">Get started <ArrowRight size={16} /></Link>
          </div>
        </div>
      </header>

      <main>
        <section className="hero-section">
          <div className="container hero-grid">
            <div className="hero-copy">
              <div className="eyebrow hero-eyebrow"><span className="eyebrow-mark" /> ACCESSIBLE CARE, TOGETHER</div>
              <h1>Healthcare communication should <em>never be a barrier.</em></h1>
              <p className="hero-subtitle">Helping deaf and hard-of-hearing patients share what matters with their doctor through accessible, patient-confirmed visual communication.</p>
              <div className="hero-buttons">
                <Link className="button button--primary button--large" to="/patient">Explore patient experience <ArrowRight size={18} /></Link>
                <Link className="button button--secondary button--large" to="/doctor/login"><Stethoscope size={18} /> Doctor workspace</Link>
              </div>
              <div className="hero-trust"><span><CheckCircle2 size={16} /> Patient stays in control</span><span><LockKeyhole size={15} /> Camera stays on device</span></div>
            </div>
            <ProductPreview />
          </div>
          <div className="hero-bottom container">
            <span>Designed for dignity and clarity</span><ArrowDownRight size={17} /><span>Prototype · Not for clinical use</span>
          </div>
        </section>

        <DemoNotice />

        <section className="section section-problem" id="problem">
          <div className="container problem-grid">
            <div>
              <span className="eyebrow">THE COMMUNICATION GAP</span>
              <h2>Being understood shouldn’t depend on who’s available.</h2>
            </div>
            <div className="problem-copy">
              <p>In a busy clinic, it can be difficult to explain pain, timing or other symptoms when communication methods do not match. Interpreter access may be limited, and unfamiliar instructions can add stress.</p>
              <p>SIGNAL CARE is a prototype exploring a clearer, patient-led way to share information—not a replacement for interpreters, clinicians or clinical judgment.</p>
            </div>
          </div>
          <div className="container problem-points">
            <div><span>01</span><b>Time-sensitive conversations</b><p>Important details can be hard to communicate in a short visit.</p></div>
            <div><span>02</span><b>Access is not always immediate</b><p>Interpretation support may not be available at the moment it is needed.</p></div>
            <div><span>03</span><b>Instructions need to be clear</b><p>Patients should be able to review, ask for a repeat and acknowledge understanding.</p></div>
          </div>
        </section>

        <section className="section section-capabilities" id="solution">
          <div className="container">
            <div className="section-heading">
              <span className="eyebrow">A MORE ACCESSIBLE CONVERSATION</span>
              <h2>One shared picture. Two people in control.</h2>
              <p>Thoughtful tools help patients express themselves and help doctors review what was actually confirmed.</p>
            </div>
            <div className="capability-grid">
              {capabilities.map(({ icon: Icon, title, copy }, index) => (
                <article className="capability-card" key={title}>
                  <div className="capability-icon"><Icon size={21} /></div>
                  <span className="capability-number">0{index + 1}</span>
                  <h3>{title}</h3>
                  <p>{copy}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="section section-flow" id="how-it-works">
          <div className="container flow-layout">
            <div className="flow-intro">
              <span className="eyebrow">HOW IT WORKS</span>
              <h2>From patient expression to shared understanding.</h2>
              <p>A short, predictable flow keeps the patient involved at every step.</p>
              <Link className="text-link" to="/patient">See the patient kiosk <ArrowRight size={16} /></Link>
            </div>
            <div className="flow-steps">
              {steps.map((step, index) => (
                <article className="flow-step" key={step.number}>
                  <div className="flow-step-rail"><span>{step.number}</span>{index < steps.length - 1 && <i />}</div>
                  <div><h3>{step.title}</h3><p>{step.copy}</p></div>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="section section-audience" id="patients">
          <div className="container audience-grid">
            <article className="audience-card audience-card--patient">
              <div className="audience-symbol"><HeartHandshake size={23} /></div>
              <span className="eyebrow">FOR PATIENTS</span>
              <h2>Your communication, your pace.</h2>
              <p>Large visual prompts, simple choices, patient confirmation and always-available manual input.</p>
              <ul>
                <li><CheckCircle2 size={16} /> Clear visual questions</li>
                <li><CheckCircle2 size={16} /> Review, correct or remove suggestions</li>
                <li><CheckCircle2 size={16} /> Captions and repeat controls</li>
              </ul>
              <Link className="button button--primary" to="/patient">Open patient kiosk <ArrowRight size={17} /></Link>
            </article>
            <article className="audience-card audience-card--doctor" id="doctors">
              <div className="audience-symbol"><Stethoscope size={23} /></div>
              <span className="eyebrow">FOR DOCTORS</span>
              <h2>Focus on the person, not the paperwork.</h2>
              <p>Review confirmed intake details, see provenance and create instructions that remain under your control.</p>
              <ul>
                <li><CheckCircle2 size={16} /> Structured intake and emergency flags</li>
                <li><CheckCircle2 size={16} /> Editable captions and rule-based drafts</li>
                <li><CheckCircle2 size={16} /> Approval and patient acknowledgement</li>
              </ul>
              <Link className="button button--secondary" to="/doctor/login">Open doctor workspace <ArrowRight size={17} /></Link>
            </article>
          </div>
        </section>

        <section className="section section-privacy" id="privacy">
          <div className="container privacy-panel">
            <div className="privacy-copy">
              <span className="eyebrow">PRIVACY BY DESIGN</span>
              <h2>Built to keep the patient in control.</h2>
              <p>Camera access is optional and requires a separate patient action. Recognition runs in the browser; this app does not upload or store camera video.</p>
            </div>
            <div className="privacy-list">
              <div><span><LockKeyhole size={18} /></span><div><b>Camera stays on the device</b><small>Structured symptom details and their confirmation status are sent; camera video is not.</small></div></div>
              <div><span><CheckCircle2 size={18} /></span><div><b>Confirmation is explicit</b><small>A prediction is never silently treated as a clinical fact.</small></div></div>
              <div><span><ShieldCheck size={18} /></span><div><b>Doctor approval comes first</b><small>Instruction drafts cannot be delivered as verified until approved.</small></div></div>
            </div>
          </div>
        </section>

        <section className="final-cta">
          <div className="container final-cta-inner">
            <div><span className="eyebrow">A BETTER WAY TO BE HEARD</span><h2>Making every patient heard.</h2><p>Explore the prototype using clearly labelled synthetic data.</p></div>
            <div className="final-cta-actions">
              <Link className="button button--white" to="/patient">Explore patient kiosk <ArrowRight size={17} /></Link>
              <Link className="button button--outline-white" to="/doctor/login">Doctor workspace <Stethoscope size={17} /></Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="public-footer">
        <div className="container footer-main">
          <div><Brand /><p>Patient-led communication for a more accessible care conversation.</p></div>
          <div className="footer-links"><a href="#solution">Overview</a><a href="#how-it-works">How it works</a><a href="#patients">Patient experience</a><a href="#doctors">Doctor experience</a></div>
          <div className="footer-links"><a href="#privacy">Privacy</a><Link to="/about">About the prototype</Link><Link to="/doctor/login">Doctor workspace</Link><Link to="/patient">Patient kiosk</Link></div>
        </div>
        <div className="container footer-bottom"><span>© SIGNAL CARE prototype</span><span><CircleHelp size={14} /> Not validated for clinical use. Never use for real patient care.</span></div>
      </footer>
    </div>
  );
}

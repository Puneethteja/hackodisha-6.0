import { AlertTriangle, BookOpenCheck, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { DemoNotice, PageTitle } from "../components/ui";

export function AboutPage({ embedded = false }: { embedded?: boolean }) {
  return (
    <div className={embedded ? "embedded-about" : "about-page"}>
      {!embedded && <header className="simple-topbar"><Link to="/" className="text-link">← Back to Signal Care</Link><DemoNotice small /></header>}
      <main className="container about-content">
        <PageTitle eyebrow="ABOUT THIS PROTOTYPE" title="Designed to support a conversation—not replace one." description="SIGNAL CARE explores accessible, patient-confirmed communication between deaf and hard-of-hearing patients and healthcare teams." />
        <div className="about-grid">
          <article className="surface-card"><BookOpenCheck size={24} /><h2>What it does</h2><p>Provides visual intake controls, confirmed structured details, a clinician-facing report, captions and doctor-approved instruction cards.</p></article>
          <article className="surface-card"><ShieldCheck size={24} /><h2>How to interpret it</h2><p>Rules are draft and pending clinician review. Recognition assets use synthetic training data and have not been validated by ISL experts.</p></article>
          <article className="surface-card surface-card--warning"><AlertTriangle size={24} /><h2>Important limitation</h2><p>This is a student prototype. Do not use it to make clinical decisions or with real patients. It is not a diagnosis or substitute for an interpreter.</p></article>
        </div>
        {!embedded && <Link className="button button--primary" to="/patient">Explore the demo <span aria-hidden="true">→</span></Link>}
      </main>
    </div>
  );
}

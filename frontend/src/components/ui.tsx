import type { ReactNode } from "react";
import { AlertCircle, Check, CircleHelp, Wifi, WifiOff } from "lucide-react";
import type { SocketStatus } from "../lib/sessionSocket";

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <a className="brand" href="/" aria-label="Signal Care home">
      <span className="brand-mark" aria-hidden="true">S</span>
      {!compact && <span className="brand-name">SIGNAL <b>CARE</b></span>}
    </a>
  );
}

export function DemoNotice({ small = false }: { small?: boolean }) {
  return (
    <div className={`demo-notice${small ? " demo-notice--small" : ""}`} role="note">
      <span className="demo-dot" />
      <span><strong>Prototype demo</strong> · Synthetic data only · Not for real patient care</span>
    </div>
  );
}

export function Notice({
  children,
  tone = "info",
  title,
}: {
  children: ReactNode;
  tone?: "info" | "success" | "warning" | "critical";
  title?: string;
}) {
  const Icon = tone === "success" ? Check : tone === "critical" ? AlertCircle : CircleHelp;
  return (
    <div className={`notice notice--${tone}`} role={tone === "critical" ? "alert" : "status"}>
      <Icon size={19} aria-hidden="true" />
      <div>{title && <strong>{title}</strong>}<div>{children}</div></div>
    </div>
  );
}

export function NetworkStatus({
  online,
  pending,
  syncError,
}: {
  online: boolean;
  pending: number;
  syncError?: string;
}) {
  return (
    <div className={`network-status${online ? " is-online" : " is-offline"}`} role="status" aria-live="polite">
      {online ? <Wifi size={16} /> : <WifiOff size={16} />}
      <span>{online ? "Connected" : "Offline"}{pending > 0 ? ` · ${pending} queued` : ""}</span>
      {syncError && <span className="sr-only"> Sync issue: {syncError}</span>}
    </div>
  );
}

export function ConnectionStatus({ status }: { status: SocketStatus }) {
  const label = {
    connecting: "Connecting",
    connected: "Live",
    reconnecting: "Reconnecting",
    offline: "Offline",
  }[status];
  return <span className={`connection-pill connection-pill--${status}`}><span />{label}</span>;
}

export function PageTitle({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="page-title">
      <div>
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="page-title-actions">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
  icon,
}: {
  title: string;
  children: ReactNode;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon">{icon ?? <CircleHelp size={25} />}</div>
      <h3>{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  );
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return <div className="loading-state" role="status"><span className="spinner" />{label}</div>;
}

export function StatusTag({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "green" | "amber" | "red" | "blue";
}) {
  return <span className={`status-tag status-tag--${tone}`}>{children}</span>;
}

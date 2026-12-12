export type UserRole = "patient" | "doctor" | "staff" | "admin";
export type SlotSource = "sign" | "tap";
export type AlertLevel = "red" | "amber" | "none";

export interface ClinicalSlot {
  id: string;
  sessionId: string;
  name: string;
  value: unknown;
  source: SlotSource;
  confidence: number;
  confirmed: boolean;
  ts: string;
}

export interface CareSession {
  id: string;
  patientId?: string | null;
  doctorId?: string | null;
  status: "created" | "intake" | "closed" | "expired";
  consent: { granted: boolean; scope: string };
  synthetic: boolean;
  createdAt: string;
  updatedAt: string;
  expiresAt: string;
  lastSeq?: number;
}

export interface CareEvent {
  sessionId: string;
  seq: number;
  ts: string;
  type: string;
  payload: Record<string, unknown>;
}

export interface ClinicalReport {
  id: string;
  sessionId: string;
  patientId?: string | null;
  confirmedClinicalSummary: {
    symptoms: ClinicalSlot[];
    location: unknown;
    severity: unknown;
    duration: unknown;
    associatedSymptoms: ClinicalSlot[];
    history: ClinicalSlot[];
  };
  unconfirmedInformation: ClinicalSlot[];
  communicationProvenance: Array<{
    name: string;
    source: SlotSource;
    confidence?: number;
    ts: string;
  }>;
  emergencyFlags: {
    matchedRuleIds: string[];
    severity: AlertLevel;
    rulesVersion: string;
    clinicianReviewed: boolean;
    draftNotice: string;
  };
  pendingQuestions: string[];
  reviewStatus: "draft" | "reviewed" | "closed";
  timestamp: string;
  disclaimer: string;
}

export interface InstructionCard {
  id: string;
  sessionId: string;
  type: string;
  params: Record<string, unknown>;
  sourceSpan: string;
  validated: boolean;
  validationReasons?: string[];
  doctorApproved: boolean;
  deliveryStatus: string;
  acknowledgementStatus?: "understood" | "repeat";
  acknowledgedAt?: string;
  verify_manually?: boolean;
  provider?: string;
}

export interface EmergencyAlert {
  id: string;
  sessionId: string;
  ruleId: string;
  level: "red" | "amber";
  status: string;
}

export interface ApiList<T> {
  [key: string]: T[];
}

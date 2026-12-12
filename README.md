# SIGNAL CARE

**Breaking the Communication Barrier in Healthcare**

SIGNAL CARE is a proposed tablet-based, AI-assisted clinical communication platform for deaf and hard-of-hearing patients and healthcare professionals. Its two-way design is intended to support a limited, validated Indian Sign Language (ISL) vocabulary for patient intake and to provide accessible, clinician-approved instructions to patients.

> **Implementation status:** The repository is currently empty. This README is a development blueprint based on the Team Plan, Track Strategy and Architecture document (PRD v1.1, 11 Dec 2026) and is not documentation of a deployed or implemented application. Every feature described below is proposed unless implementation evidence is later added.

## Table of Contents

- [1. Project Identity](#1-project-identity)
- [2. Architectural Principles](#2-architectural-principles)
- [3. Final Technology Architecture](#3-final-technology-architecture)
- [4. Complete System Architecture](#4-complete-system-architecture)
- [5. Patient-to-Doctor Workflow](#5-patient-to-doctor-workflow)
- [6. Doctor-to-Patient Workflow](#6-doctor-to-patient-workflow)
- [7. Sponsor Track Integration](#7-sponsor-track-integration)
- [8. Team Structure](#8-team-structure)
- [9. Interface Contracts](#9-interface-contracts)
- [10. Proposed API Design](#10-proposed-api-design)
- [11. Proposed Database Architecture](#11-proposed-database-architecture)
- [12. Offline-First Design](#12-offline-first-design)
- [13. Privacy and Security](#13-privacy-and-security)
- [14. Data Collection and Model Evaluation](#14-data-collection-and-model-evaluation)
- [15. Development Roadmap](#15-development-roadmap)
- [16. Sponsor Judge Demonstration](#16-sponsor-judge-demonstration)
- [17. Risks and Open Questions](#17-risks-and-open-questions)
- [18. Required Mermaid Diagrams](#18-required-mermaid-diagrams)

---

## 1. Project Identity

### 1.1 Problem

Deaf and hard-of-hearing patients can struggle to communicate pain location, onset, duration, severity, associated symptoms and other medically relevant details in busy hospitals or clinics. Communication gaps can delay intake and lead to incomplete or misunderstood information.

### 1.2 Proposed Solution

**Patient to doctor:**

`Camera -> MediaPipe -> landmark extraction -> ONNX recognition -> confidence gate -> patient confirmation -> slot engine -> clinical report`

**Doctor to patient:**

`Doctor speech -> Gnani Vachana STT -> live transcript -> parser or optional FeatherlessAI drafter -> shared validator -> doctor approval -> visual cards/captions`

The platform assists clinical communication. It does not diagnose, prescribe or replace qualified interpreters or medical professionals.

### 1.3 Target Users

- Deaf and hard-of-hearing patients
- Doctors and nurses
- Triage and reception staff
- Clinical accessibility staff
- Controlled hospital or clinic demonstrations

### 1.4 Product Principles

- Recognition is limited to a validated, bounded ISL vocabulary.
- Recognition remains uncertain until the patient confirms it.
- The browser performs patient-side recognition.
- The backend uses deterministic rules for patient intake.
- Doctor-facing AI is optional.
- Human clinical review is mandatory.

---

## 2. Architectural Principles

### 2.1 No LLM in Patient-to-Doctor Processing

The patient-to-doctor pipeline must not use an LLM. It uses:

1. browser camera input;
2. MediaPipe landmarks;
3. a temporal ONNX sign classifier;
4. confidence gating;
5. patient confirmation;
6. a rule-based slot engine;
7. a confirmed-slot clinical report.

### 2.2 Recognition Runs in the Tablet Browser

The React/TypeScript Chrome PWA uses:

- MediaPipe Hand Landmarker;
- MediaPipe Pose Landmarker;
- ONNX Runtime Web;
- a pruned and INT8-quantized temporal model.

The backend must not receive patient camera frames or raw patient video.

### 2.3 Never Guess a Sign

Recognition returns top-three candidates and also supports appropriate NO-SIGN and UNKNOWN handling.

Initial tuning values:

| Value | Initial value | Status |
|---|---:|---|
| Confidence threshold | `0.85` | Initial tuning target |
| Top-two margin | `0.20` | Initial tuning target |
| Starting/recovery threshold | `0.60` | Initial tuning target |

These values are not measured performance results. If confidence is low or candidates are ambiguous:

- ask for a repeat;
- show manual visual options;
- keep the candidate unconfirmed;
- do not enter clinical facts into the final report.

### 2.4 Mandatory Patient Confirmation

Every recognized clinical slot must include provenance and confirmation state. A report contains only confirmed slots.

Example slot:

```json
{
  "name": "symptom",
  "value": "abdominal pain",
  "source": "sign",
  "confidence": 0.92,
  "confirmed": true,
  "ts": "timestamp"
}
```

This is a proposed data structure, not an existing API contract.

### 2.5 Optional and Restricted Doctor-Facing LLM

FeatherlessAI may draft optional doctor instruction cards. It must:

- run through the FastAPI backend;
- use an OpenAI-compatible API;
- use the same validator as rule-based cards;
- validate numbers, drug names, dosage, timing and transcript consistency;
- be reviewable and explicitly approved by a doctor;
- never independently prescribe or make clinical decisions.

If the LLM is unavailable or rejected, rule-based cards or verbatim captions remain available.

---

## 3. Final Technology Architecture

| Layer | Proposed Technology | Responsibility |
|---|---|---|
| Patient frontend | React / TypeScript | Accessible kiosk |
| Doctor dashboard | React / TypeScript | Clinical dashboard |
| PWA | Chrome Progressive Web App | Tablet deployment |
| Computer vision | MediaPipe Hand Landmarker + Pose Landmarker | Browser landmark extraction |
| ML runtime | ONNX Runtime Web | Browser-side sign inference |
| Model training | Python / PyTorch | Offline sign classifier training |
| Recognition model | 1D-TCN or 2-layer GRU | Temporal sign classification |
| Backend | FastAPI | REST and WebSocket coordination |
| Database | MongoDB Atlas | Session and clinical data |
| Speech recognition | Gnani Vachana | Doctor speech-to-text |
| Optional LLM | FeatherlessAI | Doctor instruction drafting |
| Text preparation | Adaption AI | Phrase corpora and parser regression data |
| Model optimization | Structured pruning + INT8 quantization | Browser model compression |
| Offline storage | IndexedDB | Client-side event queue |
| Deployment | Vercel + Render | Frontend and backend |

No version, configuration or installed dependency is assumed. Sponsor service availability and API terms are unverified until team accounts are confirmed.

---

## 4. Complete System Architecture

### 4.1 Overall Proposed Architecture

```mermaid
flowchart LR
    subgraph Patient["A. Patient Kiosk - Tablet/Chrome PWA"]
        Consent[Consent Screen]
        Camera[Camera Input]
        Hands[MediaPipe Hand Landmarker]
        Pose[MediaPipe Pose Landmarker]
        Normalize[Feature Normalization]
        Segment[Temporal Segmentation]
        ONNX[ONNX Runtime Web]
        Gate[Confidence Gate]
        Confirm[Patient Confirmation]
        Slots[Rule-Based Slot Engine]
        LocalRules[Local Emergency and Intake Rules]
        Queue[IndexedDB Offline Queue]
        PatientUI[Captions, Cards and Verified ISL Clips]

        Consent --> Camera
        Camera --> Hands
        Camera --> Pose
        Hands --> Normalize
        Pose --> Normalize
        Normalize --> Segment
        Segment --> ONNX
        ONNX --> Gate
        Gate --> Confirm
        Confirm --> Slots
        Slots --> LocalRules
        LocalRules --> Queue
        Queue --> PatientUI
    end

    subgraph Backend["B. Backend - FastAPI"]
        REST[REST API]
        WS[WebSocket Hub]
        Rules[Rule Engine]
        Report[Report Builder]
        Instructions[Instruction Service]
        Parser[Instruction Parser]
        Validator[Shared Validator]
        Approval[Doctor Approval Gate]
        STT[Gnani STT Proxy]
        LLM[Optional FeatherlessAI Proxy]
        Mongo[(MongoDB Atlas)]

        REST --> Rules
        Rules --> Report
        REST --> Instructions
        Instructions --> Parser
        Parser --> Validator
        LLM --> Validator
        Validator --> Approval
        WS --> Mongo
        Report --> Mongo
        Approval --> WS
        STT --> WS
    end

    subgraph Doctor["C. Doctor Dashboard - Laptop"]
        Sessions[Live Session List]
        Reports[Clinical Reports]
        Confirmed[Confirmed Symptoms and Provenance]
        Emergency[Emergency Alert Banner and Sound]
        Mic[Microphone Panel]
        Transcript[Live Transcript]
        Preview[Instruction Card Preview]
        Send[Send Button]
        Notes[Doctor Notes]

        Sessions --> Reports
        Reports --> Confirmed
        Confirmed --> Emergency
        Mic --> Transcript
        Transcript --> Preview
        Notes --> Preview
        Preview --> Send
    end

    Queue -->|Structured confirmed events only| REST
    REST --> Sessions
    WS -->|Live updates| Doctor
    Doctor -->|Approved instruction| REST
    REST -->|Verified cards and captions| PatientUI
```

### 4.2 Browser Recognition Boundary

```mermaid
flowchart LR
    Frames[Live Camera Frames] --> MPHands[MediaPipe Hand Landmarker]
    Frames --> MPPose[MediaPipe Pose Landmarker]
    MPHands --> Features[Feature Normalization]
    MPPose --> Features
    Features --> Temporal[Temporal Segmentation]
    Temporal --> ONNX[ONNX Runtime Web]
    ONNX --> Top3[Top-Three Candidates]
    Top3 --> Gate{Decision}
    Gate -->|single| Confirm[Patient Confirmation]
    Gate -->|top2| Choices[Show Candidate Choices]
    Gate -->|retry| Repeat[Repeat or Manual Option]
    Choices --> Confirm
    Confirm --> Slot[Confirmed Clinical Slot]
    Slot --> Queue[IndexedDB Queue]
```

No camera frame, raw video or landmark stream from this pipeline is sent to the backend in the proposed privacy architecture.

### 4.3 Offline Model Development Pipeline

```mermaid
flowchart LR
    Capture[Capture Tool] --> Collect[Landmark Collection]
    Collect --> QA[Data QA]
    QA --> Train[PyTorch Model Training]
    Train --> Export[ONNX Export]
    Export --> Prune[Structured Pruning]
    Prune --> FineTune[Fine-Tuning]
    FineTune --> Quantize[INT8 Quantization]
    Quantize --> ONNX[Browser ONNX Asset]
    ONNX --> Integrate[Browser Integration]
```

---

## 5. Patient-to-Doctor Workflow

```mermaid
flowchart TD
    Open[Patient opens kiosk] --> Consent{Consent provided?}
    Consent -->|No| Decline[Alternative communication or exit]
    Consent -->|Yes| Session[Start intake session]
    Session --> Camera[Capture live camera frames]
    Camera --> Quality[Quality hints]
    Quality --> Landmarks[MediaPipe hand and pose landmarks]
    Landmarks --> Normalize[Normalize features]
    Normalize --> Segment[Temporal segmentation]
    Segment --> Candidates[ONNX top-three candidates]
    Candidates --> Gate{Confidence decision}
    Gate -->|High confidence: single| Review[Show recognized sign]
    Gate -->|Ambiguous: top2| Choices[Show candidate choices]
    Gate -->|Low confidence or unknown| Repeat[Ask repeat or use manual options]
    Repeat --> Camera
    Choices --> PatientChoice[Patient selects or confirms]
    Review --> Confirm{Patient confirms or corrects?}
    PatientChoice --> Confirm
    Confirm -->|Correct| Choices
    Confirm -->|Confirm| Slot[Update confirmed slot]
    Slot --> Rule[Local slot and next-question rules]
    Rule --> Question{More required information?}
    Question -->|Yes| Display[Display one visual question]
    Display --> Camera
    Question -->|No| Summary[Generate local summary]
    Summary --> FinalConfirm{Patient final confirmation?}
    FinalConfirm -->|No| Edit[Patient correction flow]
    Edit --> Summary
    FinalConfirm -->|Yes| Event[Send confirmed structured events]
    Event --> Backend[FastAPI receives events]
    Backend --> Report[Generate report from confirmed slots]
    Report --> Emergency[Evaluate R1-R7 with human review]
    Emergency --> Dashboard[Update doctor dashboard in real time]
```

### Required Behavior

- no LLM;
- no patient video upload;
- no cloud inference;
- no unconfirmed clinical data in the final report;
- local rule evaluation when connectivity is unavailable;
- one question per screen;
- visual controls are valid alternatives to sign recognition;
- final report generation requires explicit patient confirmation.

The exact definitions of emergency rules R1-R7 were not included in the available README source and remain to be supplied by the clinician-reviewed PRD.

---

## 6. Doctor-to-Patient Workflow

```mermaid
flowchart TD
    Open[Doctor opens patient session] --> Mic[Doctor activates microphone]
    Mic --> Backend[Audio sent to FastAPI STT proxy]
    Backend --> Gnani{Gnani Vachana available?}
    Gnani -->|Yes| Stream[Streaming transcript]
    Gnani -->|No| Fallback1[Browser Web Speech API]
    Fallback1 -->|Unavailable| Typed[Typed text]
    Typed -->|Unavailable| Quick[Bundled quick phrases]
    Stream --> Dashboard[Live transcript in doctor dashboard]
    Quick --> Dashboard
    Dashboard --> Correct[Doctor reviews and corrects transcript]
    Correct --> MakeCards[Doctor clicks Make Cards]
    MakeCards --> Rules[Rule-based parser creates cards]
    MakeCards --> LLM{Featherless provider selected?}
    LLM -->|Yes| Draft[Optional alternative card drafting]
    LLM -->|No| Validate
    Rules --> Validate[Shared card validator]
    Draft --> Validate
    Validate --> Result{Numbers, medicines, dosage, timing and source valid?}
    Result -->|No| Reject[Reject unsafe or unsupported information]
    Reject --> FallbackCards[Use rule-based cards or verbatim transcript]
    FallbackCards --> Preview
    Result -->|Yes| Preview[Doctor previews cards]
    Preview --> Approved{Doctor explicitly approves?}
    Approved -->|No| Correct
    Approved -->|Yes| Send[Send approved cards]
    Send --> Kiosk[Kiosk displays captions and pictograms]
    Kiosk --> Ack{Patient acknowledges?}
    Ack -->|Understood| AckSent[Send acknowledgement]
    Ack -->|Repeat| Repeat[Display again or offer repeat]
    Repeat --> Kiosk
    AckSent --> Dashboard2[Display acknowledgement on dashboard]
```

### STT Fallback Chain

1. Gnani Vachana
2. Browser Web Speech API
3. Typed text
4. Bundled quick phrases

Gnani Vachana must not be a critical dependency.

### Instruction Validation

The rule-based and optional LLM outputs must pass the same backend validator. The validator checks:

- numbers;
- drug names;
- dosage;
- timing;
- consistency with the source transcript.

Only doctor-approved cards are sent to the patient kiosk.

---

## 7. Sponsor Track Integration

### 7.1 Gnani Vachana

**Role:** Primary streaming doctor speech-to-text.

Planned capabilities:

- English and Hindi;
- Hindi-English code-switching where supported;
- live captions;
- optional companion speech mode;
- optional patient report readout through Timbre TTS.

API keys remain in the backend. The frontend does not receive provider credentials. Gnani is not on the patient recognition critical path.

Fallback order is defined in [Doctor-to-Patient Workflow](#6-doctor-to-patient-workflow).

### 7.2 FeatherlessAI

**Role:** Optional LLM for doctor instruction card drafting and optional Hindi caption translation.

Rules:

- backend-only API access;
- OpenAI-compatible provider interface;
- `rules` or `llm` provider selection;
- same validator for both providers;
- mandatory doctor approval;
- no patient sign or symptom interpretation;
- no autonomous clinical decision or prescription.

If provider access or JSON reliability is insufficient, rule-based drafting remains the default.

### 7.3 Adaption AI

**Role:** Adaptive text preparation.

Planned usage:

- English phrase corpus;
- Hindi phrase corpus;
- Hinglish phrase corpus;
- instruction-parser regression data;
- optional text-side intent classifier.

Adaption AI does not process sign landmarks. Synthetic phrases must be labelled `synthetic`. Final parser evaluation must use a separately held-out human-written test set.

### 7.4 Prune / Model Optimization

The official sponsor track description is not confirmed. The README therefore treats the integration as model compression only.

Planned workflow:

1. establish a float32 baseline;
2. record parameter count and file size;
3. measure browser loading time;
4. measure tablet inference latency;
5. apply structured pruning;
6. fine-tune the pruned model;
7. apply INT8 quantization;
8. export browser-compatible ONNX;
9. compare against unseen signers.

| Model | Parameters | File Size | Load Time | Inference Latency | Unseen-Signer Accuracy |
|---|---|---|---|---|---|
| Float32 | Measured | Measured | Measured | Measured | Measured |
| Pruned | Measured | Measured | Measured | Measured | Measured |
| INT8 | Measured | Measured | Measured | Measured | Measured |

No performance numbers are claimed.

### 7.5 ResumeFit

No confirmed technical integration exists. It remains pending and must not receive unrelated project data or be forced into the architecture.

---

## 8. Team Structure

The team consists of exactly four members.

| Member | Role | Ownership |
|---|---|---|
| Raghavendra | Frontend Engineer | Patient kiosk, doctor dashboard, Chrome PWA, captions and visual card renderer |
| Ashish Raj | Backend Engineer | FastAPI, REST, WebSocket, MongoDB, rule engine, report builder, instruction service, STT/LLM proxies and deployment |
| Vardhan | Data Scientist | Data collection protocol, signer recruitment, dataset QA, text corpora and evaluation metrics |
| Puneeth | ML Engineer | Capture tool, sign classifier, model training, ONNX export, pruning, quantization and browser recognition module |

### Ownership Boundaries

- Raghavendra consumes Puneeth's recognition module through the frozen [Recognition Interface](#recognition-interface).
- Raghavendra does not modify landmark extraction or ONNX inference internals.
- Puneeth owns capture, landmarks and recognition implementation.
- Vardhan owns data quality and evaluation.
- Ashish owns backend APIs, shared business rules and third-party proxies.
- Interface changes require team review and contract updates before integration.

---

## 9. Interface Contracts

The following interfaces are **proposed frozen contracts**. Field details must be validated against implementation before finalization.

### Recognition Interface

```typescript
start(videoElement: HTMLVideoElement): void
stop(): void

onQuality(hint: "hands_out_of_frame" | "too_dark" | "ok"): void

onCandidates(
  top3: Candidate[],
  decision: "single" | "top2" | "retry"
): void

manualStart(): void
manualDone(): void
```

Recognition decisions:

- `single`: candidate meets the configured confidence and margin gates;
- `top2`: candidate choices are presented for patient selection;
- `retry`: repeat or alternative input is required.

### Slot Structure

```json
{
  "name": "symptom",
  "value": "abdominal pain",
  "source": "sign",
  "confidence": 0.92,
  "confirmed": true,
  "ts": "timestamp"
}
```

### WebSocket Event

```json
{
  "sessionId": "session-id",
  "seq": 1,
  "ts": "timestamp",
  "type": "event-type",
  "payload": {}
}
```

The sequence number supports replay and out-of-order detection.

### Instruction Card

```json
{
  "type": "medication",
  "params": {},
  "sourceSpan": "source transcript",
  "validated": true,
  "doctorApproved": false
}
```

### Ruleset

```json
{
  "version": "1.0",
  "clinicianReviewed": false,
  "rules": [
    {
      "id": "R1",
      "when": {},
      "level": "high"
    }
  ]
}
```

The exact R1-R7 definitions must come from a clinician-reviewed PRD or clinical rules-of-use document. They must not be invented.

---

## 10. Proposed API Design

> **No backend API is implemented in the repository.** Routes and events below are proposed and require implementation confirmation.

### 10.1 REST Endpoints from the Architecture

| Method | Proposed Route | Purpose | Status |
|---|---|---|---|
| POST | `/sessions/{id}/instructions/draft` | Generate instruction cards using `rules` or optional `llm` | Proposed |
| POST | `/sessions/{id}/report/readout` | Generate text for optional Gnani TTS report readout | Proposed, P1 |

The instruction draft request should include:

```json
{
  "provider": "rules",
  "transcript": "source transcript",
  "context": {}
}
```

The allowed provider values are `rules` and `llm`.

The response must expose at minimum:

```json
{
  "cards": [],
  "validated": true,
  "verify_manually": true
}
```

`verified_manually` must not be interpreted as clinical approval. The doctor must explicitly approve the cards before delivery.

If the original PRD contains additional endpoints, they should be added here after the PRD is available. This README does not infer or fabricate endpoints that lack source evidence.

### 10.2 WebSocket

**Route:** `/ws/stt/{sessionId}`

Purpose:

- accept approved doctor audio chunks through the backend STT proxy;
- stream Gnani Vachana transcript events;
- return fallback and status events to the doctor dashboard and patient session;
- never accept patient camera frames or raw patient video.

Example event:

```json
{
  "sessionId": "session-id",
  "seq": 42,
  "ts": "timestamp",
  "type": "stt.partial",
  "payload": {
    "text": "Take",
    "language": "en-IN",
    "confidence": null
  }
}
```

Confidence values are not guaranteed until implementation and provider testing.

---

## 11. Proposed Database Architecture

MongoDB Atlas is the proposed persistent database.

### 11.1 Database Principles

- FastAPI remains stateless.
- Persistent session state, reports and events live in MongoDB.
- A TTL index is proposed for 24-hour deletion.
- Session state uses sequence numbers for replay.
- Confirmed clinical slots are persisted.
- Reports contain confirmed slots only.
- Instruction cards and their approval state are persisted.
- Communication events and emergency alerts are auditable.
- Patient video is never stored or uploaded.

The exact TTL implementation and retention exceptions require operational and legal review. The 24-hour retention policy is a proposed default, not current behavior.

### 11.2 Logical Entities

| Entity | Purpose |
|---|---|
| Session | Patient and staff session state |
| PatientConsent | Explicit consent state and timestamp |
| ClinicalSlot | Structured value, source, confidence and confirmation |
| ClarificationResponse | Answer, correction and confirmation state |
| ClinicalReport | Confirmed-slot report and review state |
| InstructionCard | Draft, validation and doctor approval state |
| CommunicationEvent | Sequenced transcript and acknowledgement events |
| EmergencyAlert | Rule ID, status and staff notification state |

### 11.3 Proposed ER Diagram

```mermaid
erDiagram
    SESSION ||--o| PATIENT_CONSENT : has
    SESSION ||--o{ CLINICAL_SLOT : contains
    SESSION ||--o{ CLARIFICATION_RESPONSE : receives
    SESSION ||--o{ CLINICAL_REPORT : produces
    SESSION ||--o{ INSTRUCTION_CARD : drafts
    SESSION ||--o{ COMMUNICATION_EVENT : records
    SESSION ||--o{ EMERGENCY_ALERT : may_create
    USER ||--o{ SESSION : staffs
    USER ||--o{ CLINICAL_REPORT : reviews
    USER ||--o{ INSTRUCTION_CARD : approves

    SESSION {
        string id
        string status
        datetime createdAt
        datetime expiresAt
        int lastSeq
    }
    PATIENT_CONSENT {
        string sessionId
        boolean granted
        datetime grantedAt
        string scope
    }
    CLINICAL_SLOT {
        string sessionId
        string name
        string value
        string source
        float confidence
        boolean confirmed
        datetime ts
    }
    CLARIFICATION_RESPONSE {
        string sessionId
        string questionId
        string response
        boolean corrected
    }
    CLINICAL_REPORT {
        string id
        string sessionId
        object confirmedSlots
        string reviewStatus
    }
    INSTRUCTION_CARD {
        string id
        string sessionId
        string provider
        object params
        boolean validated
        boolean doctorApproved
    }
    COMMUNICATION_EVENT {
        string sessionId
        int seq
        datetime ts
        string type
        object payload
    }
    EMERGENCY_ALERT {
        string id
        string sessionId
        string ruleId
        string level
        string status
    }
```

Schema validation, indexes and TTL configuration must be implemented and verified after source code exists.

---

## 12. Offline-First Design

### Works Without Network Connectivity

- camera capture;
- MediaPipe Hand and Pose landmark extraction;
- feature normalization;
- temporal segmentation;
- ONNX browser recognition;
- top-three confidence gating;
- patient confirmation;
- local symptom slot engine;
- local next-question rules;
- local emergency rule evaluation;
- bundled quick phrases;
- IndexedDB offline event queue.

### Requires Connectivity

- synchronization with the backend;
- doctor dashboard updates;
- Gnani hosted STT;
- optional FeatherlessAI drafting;
- MongoDB persistence;
- cross-device communication;
- hosted report readout.

### Event Replay

The browser stores necessary structured events in IndexedDB with:

- session ID;
- sequence number;
- timestamp;
- event type;
- payload.

When connectivity returns, events are replayed in sequence. The backend detects gaps or duplicate sequence numbers and rejects or reconciles events according to a finalized replay contract.

The entire application is not offline. It is offline-capable for patient intake and local recognition.

---

## 13. Privacy and Security

### Mandatory Principles

- Patient video never leaves the tablet browser.
- The backend receives only necessary structured events and confirmed information.
- API keys remain on the backend.
- No secret is placed in frontend bundles.
- Patient consent is required.
- Outgoing instructions require doctor approval.
- Reports use confirmed clinical slots only.
- A doctor makes the final clinical decision.
- No autonomous diagnosis or prescription occurs.
- Any demo audio sent to a hosted speech API is doctor voice only.
- Demo data uses synthetic patients.

### Proposed Controls

- role-based access;
- least-privilege staff accounts;
- authenticated REST and WebSocket sessions;
- TLS for backend communication;
- provider credential secret storage;
- input validation and rate limiting;
- no sensitive payloads in application logs;
- MongoDB encryption and network restrictions;
- retention and deletion policies;
- access and correction audit trails.

Before a real-patient pilot, applicable privacy requirements—including the DPDP Act 2023—must be evaluated by qualified reviewers. This README makes no claim of regulatory compliance.

---

## 14. Data Collection and Model Evaluation

### Proposed Vocabulary and Dataset

The planning target is a limited 24-sign healthcare vocabulary, subject to validated ISL expert review and data availability. The original PRD v1.1 and exact sign list were not available in the repository materials, so no final 24-sign list is invented here.

FDMSE-ISL is a candidate dataset mentioned in the reference material, but licensing, signer coverage, accessibility and medical relevance remain unverified. The team must confirm access and rights before use. Any other ISL dataset requires the same source provenance and license review.

### Proposed Collection

- obtain explicit signer consent;
- target at least five signers initially;
- include at least one qualified ISL signer;
- collect NO-SIGN samples;
- collect UNKNOWN samples;
- balance classes where technically feasible;
- use signer-wise train/test splits;
- perform landmark-only capture;
- never store raw video for the proposed recognition pipeline;
- use mirroring, speed, scale and noise augmentation where they preserve sign meaning.

### Evaluation

Measured values must be kept separate from targets.

Recognition metrics:

- per-class accuracy;
- confusion matrix;
- unseen-signer top-1 accuracy;
- top-3 recognition;
- patient correction rate;
- model size;
- browser model load time;
- tablet inference latency.

Instruction metrics:

- parser accuracy on 30 human-written held-out phrases;
- parser accuracy on labelled synthetic phrases;
- source-transcript consistency;
- validator rejection rate;
- false acceptance of unsupported numbers or medicines.

Emergency testing:

- separate R1-R7 test scenarios;
- clinician review before final rule activation;
- test confirmation and missed-confirmation behavior.

Synthetic and human-written datasets must be clearly labelled and evaluated separately.

---

## 15. Development Roadmap

### Phase 1: Spikes and Foundation

All four members:

- repository setup;
- API contract freeze;
- deployment setup;
- sponsor accounts and keys;
- ISL expert outreach;
- five technical spike tests from PRD 13.4.

The five spikes, hardware targets and acceptance criteria are not reproduced here unless the authoritative PRD is available. No spike results are claimed.

### Phase 2: Tap-First Working Loop

Raghavendra and Ashish:

- consent;
- patient intake using visual controls;
- clinical report;
- doctor dashboard;
- emergency alerts;
- WebSocket synchronization.

Puneeth develops capture and recognition.
Vardhan starts data collection.

The complete basic demo must work without sign recognition.

### Phase 3: Recognition and Speech

- train the sign model;
- export ONNX;
- prune and quantize;
- integrate browser recognition;
- implement Gnani STT proxy;
- implement the instruction parser;
- implement the shared validator;
- implement visual cards.

Featherless drafting and Hindi support must integrate before parser/validator work is finalized so all outputs use the same validation pipeline.

### Phase 4: Integration and Emergency Rules

- complete end-to-end integration;
- test R1-R7;
- implement the IndexedDB offline event queue;
- verify dashboard synchronization.

### Phase 5: Testing and Demonstration

- low-light testing;
- unseen-signer testing;
- recognition performance testing;
- parser validation;
- emergency test set;
- demo recording;
- backup video;
- final rehearsal.

No hackathon duration is invented.

---

## 16. Sponsor Judge Demonstration

### Gnani Demonstration

The doctor speaks in a Hindi-English mix:

- live captions appear on the patient kiosk;
- instruction cards are generated;
- numbers and source consistency are validated;
- the approved text is displayed.

### FeatherlessAI Demonstration

Using the same doctor transcript:

1. show optional LLM card drafting;
2. introduce an incorrect dosage in a test case;
3. show the shared validator reject it;
4. show fallback to rule-based cards or verbatim captions.

### Adaption AI Demonstration

Show the phrase corpus before and after Adaption-based preparation:

- compare held-out human-written phrases;
- compare synthetic phrases;
- label synthetic data clearly;
- report separate accuracy values.

### Prune Demonstration

Show measured float32, pruned and INT8 browser models. Keep baseline, target and achieved values clearly separated.

---

## 17. Risks and Open Questions

- No confirmed ISL expert or signer access yet.
- Prune's official track description is pending verification.
- ResumeFit has no confirmed technical integration.
- Gnani, FeatherlessAI and Adaption AI free credits and limits are unverified.
- Featherless model selection is pending JSON-schema reliability tests.
- Hardware spike tests are not yet completed.
- Recognition performance values are targets, not measured results.
- Emergency rules R1-R7 require clinician review.
- Real-patient pilot requires privacy and legal review.
- FDMSE-ISL or the exact 24-sign vocabulary has not been included as verified data access or a final sign list.
- Original PRD v1.1 route and schema details not available in the team architecture source remain pending.

---

## 18. Required Mermaid Diagrams

This README includes diagrams for:

1. overall system architecture;
2. patient-to-doctor workflow;
3. doctor-to-patient workflow;
4. browser-side AI recognition pipeline;
5. backend service interactions;
6. database ER model;
7. offline versus online capabilities;
8. model training and optimization pipeline;
9. deployment architecture.

### 18.1 Backend Service Interaction Sequence

```mermaid
sequenceDiagram
    participant Doctor
    participant Dashboard as Doctor Dashboard
    participant API as FastAPI
    participant STT as Gnani STT Proxy
    participant Validator as Card Validator
    participant LLM as Optional FeatherlessAI
    participant DB as MongoDB Atlas
    participant Kiosk as Patient Kiosk

    Doctor->>Dashboard: Open session and speak
    Dashboard->>API: POST or WebSocket audio chunks
    API->>STT: Proxy approved audio
    STT-->>API: Partial and final transcript
    API-->>Dashboard: Stream transcript events
    Dashboard->>API: Make Cards request
    API->>Validator: Parse rule-based cards
    opt Optional Featherless drafting
        API->>LLM: Draft alternative cards
        LLM-->>API: Proposed cards
        API->>Validator: Validate proposed cards
    end
    Validator-->>API: Validated cards
    API-->>Dashboard: Cards awaiting doctor approval
    Dashboard->>API: Doctor approves cards
    API->>DB: Store approved cards and event
    API-->>Kiosk: Send approved cards and captions
    Kiosk-->>API: Understood or Repeat acknowledgement
    API->>DB: Store acknowledgement
    API-->>Dashboard: Update acknowledgement
```

### 18.2 Offline versus Online Architecture

```mermaid
flowchart LR
    subgraph Offline["Offline-Capable on Tablet"]
        Camera[Camera]
        MP[MediaPipe]
        ONNX[ONNX Runtime]
        Gate[Confidence Gate]
        Confirm[Patient Confirmation]
        Slot[Slot Engine]
        Rules[Local Rules]
        IDB[IndexedDB Queue]
        Phrases[Bundled Quick Phrases]

        Camera --> MP
        MP --> ONNX
        ONNX --> Gate
        Gate --> Confirm
        Confirm --> Slot
        Slot --> Rules
        Rules --> IDB
    end

    subgraph Online["Connectivity Required"]
        Sync[Backend Synchronization]
        Dashboard[Doctor Dashboard]
        STT[Gnani STT]
        LLM[FeatherlessAI]
        Mongo[(MongoDB Atlas)]

        Sync --> Dashboard
        Sync --> Mongo
        Dashboard --> STT
        STT --> Dashboard
        Dashboard --> LLM
    end

    IDB -->|Structured event replay| Sync
    Rules --> Phrases
```

### 18.3 Deployment Architecture

```mermaid
flowchart TB
    Tablet[Tablet Chrome PWA]
    Laptop[Doctor Laptop Dashboard]

    subgraph Vercel["Vercel - Proposed"]
        UI[React and TypeScript Frontend]
    end

    subgraph Render["Render - Proposed"]
        API[FastAPI REST API]
        WS[WebSocket Hub]
        STT[Gnani STT Proxy]
        LLM[FeatherlessAI Proxy]
        Validator[Parser and Shared Validator]
    end

    subgraph Cloud["Cloud Services - Proposed"]
        Mongo[(MongoDB Atlas)]
    end

    Tablet -->|HTTPS UI assets| UI
    Laptop -->|HTTPS UI assets| UI
    UI -->|HTTPS REST| API
    UI <-->|WSS| WS
    API --> Validator
    API --> STT
    API --> LLM
    API --> Mongo
    WS --> Mongo
```

Patient camera frames remain inside the tablet PWA and are not part of the Vercel or Render traffic.

---

## Final Development Rule

Before implementation, teams must freeze the recognition interface, slot structure, WebSocket event format, instruction card schema and ruleset. All changes must preserve:

- browser-side patient recognition;
- no LLM in patient-to-doctor processing;
- mandatory patient confirmation;
- confirmed-slot-only reports;
- mandatory doctor approval;
- backend-only secrets;
- no patient video upload.

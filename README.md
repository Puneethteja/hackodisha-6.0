# SIGNAL CARE

**Breaking the Communication Barrier in Healthcare**

SIGNAL CARE is a proposed AI-assisted, tablet-based clinical communication platform for deaf and hard-of-hearing patients and healthcare professionals. It is designed around Indian Sign Language (ISL), computer vision, speech recognition, structured symptom capture, and accessible doctor-to-patient communication.

> **Implementation status:** This repository is currently empty. This document is the technical blueprint for future development, not documentation of a working application. All features, APIs, database collections, architecture components, and deployment choices described below are planned unless explicitly stated otherwise.

## Table of Contents

- [Project Overview](#project-overview)
- [Understanding the Problem](#understanding-the-problem)
- [Proposed Solution](#proposed-solution)
- [Core Features and Modules](#core-features-and-modules)
- [Complete System Architecture](#complete-system-architecture)
- [End-to-End Workflow Diagrams](#end-to-end-workflow-diagrams)
- [Technology Stack](#technology-stack)
- [ISL Dataset and Model Strategy](#isl-dataset-and-model-strategy)
- [Proposed Backend Architecture](#proposed-backend-architecture)
- [Proposed API Design](#proposed-api-design)
- [Proposed Database Design](#proposed-database-design)
- [Frontend Design and User Experience](#frontend-design-and-user-experience)
- [Medical Safety and Privacy](#medical-safety-and-privacy)
- [Development Roadmap](#development-roadmap)
- [Team Responsibilities](#team-responsibilities)
- [Testing Strategy](#testing-strategy)
- [Deployment Strategy](#deployment-strategy)
- [Known Challenges and Future Scope](#known-challenges-and-future-scope)
- [References and Acknowledgements](#references-and-acknowledgements)

## Project Overview

### Project Name and Tagline

- **Name:** SIGNAL CARE
- **Tagline:** Breaking the Communication Barrier in Healthcare
- **Category:** AI, healthcare accessibility, computer vision, natural language processing

### Problem Statement

Deaf and hard-of-hearing patients can struggle to communicate accurately in busy hospitals, clinics, and emergency departments when qualified sign-language interpreters are unavailable. A consultation may require detailed information such as:

- symptom location;
- onset and duration;
- severity;
- associated symptoms;
- relevant medical history;
- allergies and current medications.

Missed or ambiguous information can delay triage, create misunderstandings, and prevent a doctor from giving clear instructions.

### Proposed Solution

SIGNAL CARE proposes a two-way communication workflow:

1. The patient uses a tablet camera to make supported ISL signs.
2. MediaPipe extracts landmarks and a temporal model recognizes candidate signs.
3. Symptom intelligence converts recognized information into structured clinical fields.
4. The clarification engine identifies missing or uncertain fields and asks visual follow-up questions.
5. The patient confirms or corrects the generated summary.
6. The doctor reviews a clinical intake report and any emergency flags.
7. The doctor speaks to the patient, and speech recognition produces captions.
8. Instructions are simplified, represented with pictograms, and, when approved and available, accompanied by verified ISL video.

The system is intended to assist, not replace, qualified interpreters or medical professionals.

### Objectives

- Reduce avoidable communication gaps during clinical intake.
- Convert a limited set of validated healthcare signs into structured data.
- Surface uncertainty instead of silently guessing.
- Produce a patient-confirmed summary for clinician review.
- Present doctor instructions in accessible text and visual formats.
- Keep human verification and clinical judgment central to every high-risk decision.

### Target Users

- Deaf and hard-of-hearing patients.
- Doctors and nurses.
- Triage and reception staff.
- Clinical accessibility coordinators.
- Hospitals or clinics piloting controlled communication workflows.

### Expected Impact

The proposed impact is faster, more complete, and more accessible communication for a clearly bounded set of supported healthcare topics. It is not intended to provide diagnosis or replace interpreter services.

### Core Differentiators

- Two-way patient and doctor communication rather than one-way translation.
- Structured symptom extraction rather than free text alone.
- Explicit confidence handling and patient confirmation.
- Clinician-approved emergency warning rules.
- Visual clarification and pictogram support.

## Understanding the Problem

Ordinary text translation tools do not provide a complete clinical communication workflow. They may:

- lack reliable ISL support;
- miss facial grammar and temporal sign context;
- fail in low-light or high-motion clinical environments;
- treat uncertain output as if it were certain;
- omit missing symptom fields;
- provide no patient confirmation or clinician review;
- store sensitive information without a defined retention model.

Healthcare communication therefore requires domain-constrained recognition, accessible interaction design, uncertainty management, human review, and clear privacy controls.

## Proposed Solution

### Patient-to-Doctor Workflow

**ISL recognition -> symptom extraction -> clarification -> patient confirmation -> clinical report**

The patient is presented with large visual prompts and can respond through signs, yes/no controls, or other accessible input. Recognition output remains a candidate until the patient confirms it.

### Doctor-to-Patient Workflow

**Doctor speech -> transcription -> text simplification -> visual instructions/captions -> verified ISL content**

The doctor uses the dashboard or microphone workflow to communicate. Transcribed text should be presented as editable output so a clinician can confirm it before patient-facing delivery.

## Core Features and Modules

### Module 1: Real-Time ISL Recognition

**Purpose:** Recognize a limited, validated set of healthcare-related ISL signs.

**User interaction:**

- Camera permission is requested explicitly.
- The patient is shown frame guidance and landmark-tracking feedback.
- Recognition status is displayed without excessive clinical jargon.
- Low-confidence or unrecognized signs trigger a correction or alternate input.

**Technical approach:**

- Capture frames from a tablet camera.
- Use MediaPipe for hand, pose, and selected facial landmarks.
- Normalize coordinates and reject poor-quality frames.
- Construct temporal sequences.
- Classify the sequence with an initially proposed LSTM or TCN model.
- Return the candidate label, confidence, and supporting metadata.

**Required input:** Video frames and camera permissions. **Output:** A candidate sign and confidence score. **Dependencies:** Computer vision, temporal recognition, confirmation, and patient-session services.

**Status:** Proposed, not implemented.

### Module 2: Medical Symptom Intelligence

**Purpose:** Convert confirmed sign sequences into structured clinical intake fields.

**Potential fields include:**

- symptom or concern;
- body location;
- onset and duration;
- severity;
- associated symptoms;
- relevant medical history;
- allergies;
- current medications.

**Technical approach:** Validate recognized terms against a constrained healthcare vocabulary, aggregate session context, and use structured-output processing only for permitted fields. No autonomous diagnosis is planned.

**Status:** Proposed, not implemented.

### Module 3: Intelligent Clarification Engine

**Purpose:** Identify missing fields and ask the smallest useful set of follow-up questions.

**Technical approach:**

- Compare extracted values against a clinician-approved field template.
- Rank missing fields by clinical relevance.
- Generate visual cards or constrained answer choices.
- Accept patient correction and repeat confirmation.
- Avoid repeated questions and unsupported assumptions.

**Status:** Proposed, not implemented.

### Module 4: Doctor-to-Patient Communication

**Purpose:** Make doctor instructions accessible in text and visual formats.

**Technical approach:**

- Capture and transcribe approved doctor speech.
- Let the clinician review and edit transcription.
- Simplify language according to a controlled healthcare terminology policy.
- Display large captions and pictograms.
- Optionally show clinician-verified ISL video for supported instructions.

**Status:** Proposed, not implemented.

### Module 5: Emergency Priority Assistance

**Purpose:** Flag clinician-approved warning patterns for immediate human attention.

**Technical approach:**

- Apply conservative rules to confirmed symptom fields.
- Attach an emergency flag to the session.
- Notify assigned clinical staff through the dashboard or an approved alert channel.
- Always require human review and follow local emergency procedures.

**Status:** Proposed, not implemented. Notification channels and rules will require clinical approval.

### Module 6: Doctor Dashboard

**Purpose:** Present an accessible patient summary to authorized clinical staff.

**Expected sections:**

- active patient sessions;
- patient-confirmed symptoms;
- duration and severity;
- associated symptoms and history;
- pending clarification;
- recognition confidence;
- emergency flags;
- report review and clinical notes.

**Status:** Proposed, not implemented.

### Module 7: Session Management

**Purpose:** Coordinate consent, communication history, reports, and retention.

**Technical approach:**

- Create a session for an authenticated or otherwise approved clinical workflow.
- Record structured events rather than storing raw video by default.
- Manage consent and retention state.
- Support report generation and authorized review.
- Define deletion and export behavior before pilot deployment.

**Status:** Proposed, not implemented.

## Complete System Architecture

```mermaid
flowchart LR
    subgraph Users
        P[Patient and Tablet]
        D[Doctor and Dashboard]
    end

    subgraph Security["Security and Access"]
        Auth[Authentication and Authorization]
        Consent[Consent and Audit Controls]
    end

    subgraph Frontend["Frontend - Proposed"]
        PK[Patient Kiosk]
        DD[Doctor Dashboard]
    end

    subgraph Backend["Backend API - Proposed FastAPI"]
        API[REST and WebSocket API]
        Session[Patient Session Service]
        Speech[Speech Processing Service]
        Report[Clinical Report Service]
        Emergency[Emergency Escalation Service]
    end

    subgraph AI["AI and CV Services - Proposed"]
        CV[Computer Vision Service]
        MP[MediaPipe Landmarks]
        Recognition[Temporal ISL Recognition]
        Symptom[Symptom Intelligence]
        Clarify[Clarification Engine]
    end

    subgraph Data["Data Layer - Proposed"]
        Mongo[(MongoDB)]
        Media[(Approved Media Storage)]
    end

    P --> PK
    D --> DD
    PK --> Auth
    DD --> Auth
    Auth --> API
    Consent --> API
    API --> Session
    PK -->|Frames and controls| CV
    CV --> MP
    MP --> Recognition
    Recognition -->|Candidate sign and confidence| Symptom
    Symptom --> Clarify
    Clarify -->|Questions and confirmation| PK
    Clarify --> Report
    Report --> Mongo
    Session --> Mongo
    Speech -->|Patient-facing instructions| PK
    D -->|Speech| Speech
    DD -->|Report review| Report
    Emergency --> DD
```

The architecture is a recommendation. Component names and technologies require implementation confirmation.

## End-to-End Workflow Diagrams

### A. Patient-to-Doctor Flowchart

```mermaid
flowchart TD
    Start[Start patient session] --> Consent{Camera and data consent}
    Consent -->|Declined| Accessible[Offer alternate communication]
    Consent -->|Approved| Camera[Open tablet camera]
    Camera --> Permission{Camera permitted?}
    Permission -->|No| Guidance[Show permission instructions]
    Guidance --> Permission
    Permission -->|Yes| Frames[Capture video frames]
    Frames --> Quality{Frames usable?}
    Quality -->|No| Feedback[Show repositioning guidance]
    Feedback --> Frames
    Quality -->|Yes| Landmarks[Extract MediaPipe landmarks]
    Landmarks --> Sequence[Build temporal sequence]
    Sequence --> Recognize[Recognize candidate sign]
    Recognize --> Confidence{Confidence acceptable?}
    Confidence -->|No| Alternative[Show uncertain or alternate options]
    Alternative --> Frames
    Confidence -->|Yes| Extract[Extract structured symptoms]
    Extract --> Missing{Required fields missing?}
    Missing -->|Yes| Clarify[Ask visual clarification]
    Clarify --> ConfirmField[Patient answers or corrects]
    ConfirmField --> Extract
    Missing -->|No| Confirm[Patient confirms clinical summary]
    Confirm --> Confirmed{Confirmed?}
    Confirmed -->|No| Corrections[Capture corrections]
    Corrections --> Extract
    Confirmed -->|Yes| Emergency{Clinician-approved warning?}
    Emergency -->|Yes| Alert[Flag session and notify staff]
    Emergency -->|No| Report[Generate proposed clinical report]
    Alert --> Report
    Report --> Review[Authorized doctor review]
```

### B. Doctor-to-Patient Flowchart

```mermaid
flowchart TD
    Start[Doctor opens patient session] --> Speech[Capture approved doctor speech]
    Speech --> Transcribe[Transcribe speech]
    Transcribe --> Review[Doctor edits or confirms transcription]
    Review --> Simplify[Simplify text with controlled vocabulary]
    Simplify --> Visual[Map instruction to approved pictograms]
    Visual --> ISL{Verified ISL video available?}
    ISL -->|Yes| AddVideo[Attach verified ISL explanation]
    ISL -->|No| Captions[Prepare captions and visual guidance]
    AddVideo --> Deliver
    Captions --> Deliver[Display patient-facing output]
    Deliver --> Received{Patient acknowledges?}
    Received -->|No| Repeat[Offer repeat or clarification]
    Repeat --> Deliver
    Received -->|Yes| Log[Record communication event]
```

### C. Sequence Diagram

```mermaid
sequenceDiagram
    participant Patient
    participant PatientUI as Patient Frontend
    participant API as Backend API
    participant CV as Computer Vision Service
    participant Model as ISL Recognition Model
    participant AI as Symptom and Clarification AI
    participant DB as Proposed Database
    participant Doctor as Doctor Dashboard

    Patient->>PatientUI: Grant consent and start session
    PatientUI->>API: Create proposed session
    API->>DB: Store consent and session state
    Patient->>PatientUI: Perform sign
    PatientUI->>CV: Send or stream approved frames
    CV->>CV: Extract and normalize landmarks
    CV->>Model: Send temporal landmark sequence
    Model-->>CV: Candidate label and confidence
    CV-->>API: Recognition result
    API->>AI: Process recognized clinical terms
    AI-->>API: Structured data and missing fields
    API->>DB: Store structured session state
    API-->>PatientUI: Recognition summary or clarification
    PatientUI->>Patient: Display confidence and question
    Patient->>PatientUI: Confirm or correct
    PatientUI->>API: Submit patient confirmation
    API->>DB: Store confirmed values
    API->>AI: Generate proposed report
    AI-->>API: Review-ready report
    API->>DB: Persist report
    API-->>Doctor: Deliver report and pending events
    Doctor->>API: Review and respond
```

### D. Deployment Architecture

```mermaid
flowchart TB
    Tablet[Tablet Browser]
    Staff[Staff Browser]

    subgraph Frontend["Frontend Hosting - Proposed"]
        Web[React or Next.js Patient and Doctor UI]
    end

    subgraph Backend["Backend Hosting - Proposed"]
        API[FastAPI API]
        WS[WebSocket or Streaming Gateway]
        AI[Recognition and AI Services]
    end

    subgraph Storage["Data Hosting - Proposed"]
        Mongo[(MongoDB)]
        Object[(Approved Media Storage)]
    end

    Tablet -->|HTTPS| Web
    Staff -->|HTTPS| Web
    Web -->|HTTPS REST| API
    Web -->|Optional WebSocket| WS
    API --> Mongo
    API --> AI
    AI --> Object
```

This deployment is planned only. No platform or infrastructure is currently configured.

### E. AI Processing Pipeline

```mermaid
flowchart LR
    Video[Tablet Video] --> Frames[Frame Capture]
    Frames --> Quality[Quality Checks]
    Quality --> Preprocess[Preprocessing]
    Preprocess --> Landmarks[MediaPipe Hand Pose and Facial Landmarks]
    Landmarks --> Normalize[Coordinate and Feature Normalization]
    Normalize --> Temporal[Temporal Sequence]
    Temporal --> Model[Isolated Sign Temporal Model]
    Model --> Sign[Candidate Sign and Confidence]
    Sign --> Mapping[Healthcare Vocabulary Mapping]
    Mapping --> Symptoms[Structured Symptom Data]
    Symptoms --> Clarify[Missing-Field Clarification]
    Clarify --> Confirm[Patient Confirmation]
    Confirm --> Report[Structured Clinical Output]
```

## Technology Stack

| Layer | Proposed Technology | Purpose | Justification |
|---|---|---|---|
| Frontend | React or Next.js | Patient kiosk and dashboard | Reusable components and responsive browser interfaces |
| Styling | Tailwind CSS | Consistent visual design | Rapid implementation of accessible layouts |
| Computer vision | MediaPipe | Hand, pose, and facial landmarks | Cross-platform landmark extraction |
| Frame processing | OpenCV | Preprocessing and quality checks | Established image and video utilities |
| AI/ML | Python and PyTorch | Temporal sign recognition | Flexible model development and inference |
| Recognition model | LSTM or TCN | Temporal sign classification | Suitable for sequence modelling; final choice requires validation |
| Backend | FastAPI | REST APIs and business logic | Typed Python APIs and asynchronous support |
| Database | MongoDB | Session and clinical document storage | Flexible proposed schema for evolving intake fields |
| Speech recognition | Whisper or a suitable managed speech API | Doctor speech transcription | Candidate provider; provider selection is not decided |
| Language processing | LLM with structured outputs | Symptom extraction and clarification | Candidate approach requiring constrained output and human review |
| Real-time communication | REST and optional WebSocket | API and live session updates | REST for requests; WebSocket for optional live events |
| Frontend hosting | Vercel or another suitable provider | Static or server-side frontend | No provider is currently selected |
| Backend hosting | Render or another suitable provider | API and AI services | No provider is currently configured |
| Media storage | Approved object storage | Restricted verified media | No storage provider or retention policy is implemented |

The proposed stack is intentionally labelled and does not imply installed dependencies.

## ISL Dataset and Model Strategy

### Dataset Selection

FDMSE-ISL is a candidate research dataset. Dataset licensing, access conditions, signer coverage, vocabulary, medical relevance, and usability must be verified with the dataset custodian before use. No access or current availability is assumed.

The project should also evaluate other appropriately licensed Indian Sign Language datasets. Third-party recordings must not be incorporated until use and redistribution rights are confirmed.

### Preprocessing

1. Validate frame dimensions and frame rate.
2. Reject frames with severe blur, occlusion, or poor lighting.
3. Extract hand, pose, and selected facial landmarks.
4. Normalize coordinates relative to the signer and view.
5. Remove low-quality or incomplete sequences.
6. Split data for signer-independent evaluation.
7. Record data provenance, consent, and licensing metadata.

### Recognition Model

Isolated gesture recognition is the initial recommended scope. It recognizes one bounded sign or phrase rather than translating continuous natural sign language.

- **LSTM:** Directly models ordered landmark sequences and is a reasonable baseline.
- **TCN:** Uses dilated convolutions for temporal patterns and may offer better parallelism.
- **Initial scope:** Approximately 20–30 healthcare signs, subject to validated and appropriately licensed data.
- **Final selection:** Compare both approaches using held-out signer-independent splits.

### Confidence and Evaluation

Candidate thresholds must be selected from validation data and then tested under clinical-simulation conditions. They must not be invented or presented as accuracy guarantees.

Recommended metrics:

- signer-independent accuracy;
- macro and weighted F1;
- per-class recall;
- confidence calibration;
- false-positive rate;
- false-negative rate;
- minimum and median inference latency.

The initial system should not present an unsupported sign as an accepted clinical fact.

## Proposed Backend Architecture

| Proposed Service | Responsibility |
|---|---|
| Authentication | Verify authorized users and session access |
| Patient Session | Create and manage sessions, state, consent, and retention |
| Video Processing | Receive frames, validate quality, and coordinate landmark extraction |
| ISL Recognition | Run temporal sign inference and confidence checks |
| Symptom Intelligence | Map recognized terms into constrained clinical fields |
| Clarification | Detect missing fields and generate visual follow-up questions |
| Speech Processing | Transcribe and prepare doctor speech for human review |
| Clinical Report | Assemble patient-confirmed structured reports |
| Emergency Escalation | Apply approved warning rules and notify staff |

Services communicate through typed FastAPI handlers. Frame streaming may use WebSocket or a suitable streaming transport after performance and privacy review.

## Proposed API Design

> **All routes below are proposed. None is implemented in the empty repository.**

### Authentication

| Method | Proposed Route | Purpose | Auth |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Establish an authenticated staff session | No |
| POST | `/api/v1/auth/logout` | End the staff session | Yes |

Login payload and response schemas will be selected during implementation. Password handling and role design must follow the selected framework and security review.

### Patient Sessions

| Method | Proposed Route | Purpose | Auth |
|---|---|---|---|
| POST | `/api/v1/sessions` | Create a patient communication session | Staff |
| GET | `/api/v1/sessions/{session_id}` | Retrieve session state | Staff |
| PATCH | `/api/v1/sessions/{session_id}/consent` | Record consent state | Staff or approved patient workflow |
| DELETE | `/api/v1/sessions/{session_id}` | Start the approved deletion workflow | Staff |

### ISL Recognition

| Method | Proposed Route | Purpose | Auth |
|---|---|---|---|
| POST | `/api/v1/recognition/infer` | Submit a frame sequence for recognition | Staff |
| POST | `/api/v1/recognition/confirm` | Confirm or correct a recognized sign | Staff |

Example proposed request:

```json
{
  "session_id": "session-id",
  "sequence_id": "sequence-id",
  "landmarks": [],
  "frame_metadata": {
    "frame_count": 0,
    "captured_at": "2026-12-12T20:42:29+05:30"
  }
}
```

Example proposed response:

```json
{
  "candidate_sign": "pain",
  "confidence": null,
  "status": "proposed-not-implemented",
  "requires_confirmation": true
}
```

The `confidence` value and landmarks schema will be decided during model integration. Do not treat `null` or sample values as implementation behavior.

### Symptom and Clarification

| Method | Proposed Route | Purpose | Auth |
|---|---|---|---|
| POST | `/api/v1/symptoms/extract` | Extract permitted structured fields | Staff |
| GET | `/api/v1/sessions/{session_id}/clarifications` | Get pending questions | Staff |
| POST | `/api/v1/sessions/{session_id}/clarifications/{question_id}/respond` | Submit a clarification response | Staff or approved patient workflow |
| POST | `/api/v1/sessions/{session_id}/confirm` | Confirm structured data | Patient/Staff workflow |

### Speech and Reports

| Method | Proposed Route | Purpose | Auth |
|---|---|---|---|
| POST | `/api/v1/speech/transcribe` | Submit or stream approved audio for transcription | Staff |
| POST | `/api/v1/sessions/{session_id}/reports` | Generate a review-ready report | Staff |
| GET | `/api/v1/sessions/{session_id}/reports/latest` | Retrieve the latest report | Staff |
| POST | `/api/v1/sessions/{session_id}/reports/{report_id}/review` | Record clinician review | Clinician |

### Doctor Dashboard and Emergency

| Method | Proposed Route | Purpose | Auth |
|---|---|---|---|
| GET | `/api/v1/dashboard/sessions` | List authorized active sessions | Staff |
| GET | `/api/v1/dashboard/sessions/{session_id}/summary` | Retrieve summary and pending items | Staff |
| POST | `/api/v1/emergency-alerts` | Create an approved emergency alert | Staff |
| GET | `/api/v1/emergency-alerts/{alert_id}` | Retrieve alert status | Staff |

### Proposed Error Responses

Implementation should use standard JSON error bodies and not expose model internals or patient data. A future contract may use:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request contains invalid or missing fields.",
    "request_id": "generated-request-id"
  }
}
```

Expected categories include `400`, `401`, `403`, `404`, `409`, `422`, `429`, and `5xx`, with each route defining its specific behavior.

## Proposed Database Design

The proposed primary database is MongoDB. No MongoDB database, collection, model, migration, or index currently exists.

| Collection | Purpose | Important fields |
|---|---|---|
| users | Staff identities and authorization metadata | `_id`, role, status, created_at |
| patients | Minimum permitted patient profile | `_id`, identifier, consent_ref, created_at |
| doctors | Clinician profile and assignment metadata | `_id`, user_id, specialty, status |
| sessions | Communication session state | `_id`, patient_id, staff_ids, consent, status, retention |
| recognized_signs | Candidate recognition events | `_id`, session_id, candidate_sign, confidence, confirmed, timestamps |
| symptoms | Structured confirmed symptoms | `_id`, session_id, fields, source, confirmation_status |
| clinical_reports | Review-ready reports | `_id`, session_id, report, review_status, clinician_id |
| clarification_responses | Questions and patient answers | `_id`, session_id, question, response, corrected |
| emergency_alerts | Clinician-approved warning events | `_id`, session_id, rule_id, status, notified_staff |
| communication_logs | Auditable text and response events | `_id`, session_id, actor, event_type, timestamps |

### Proposed Relationships

- One patient may have multiple sessions.
- A doctor or other authorized staff member may be associated with sessions according to role and assignment.
- One session has recognition events, clarification responses, symptoms, reports, alerts, and communication logs.
- Reports and alerts reference the session and the authorized reviewing actor.

Raw video should not be stored in MongoDB. If approved for a defined purpose, restricted object storage should reference a session and deletion policy.

### Proposed Logical ER Diagram

```mermaid
erDiagram
    USER ||--o{ SESSION : staff_assigned
    PATIENT ||--o{ SESSION : participates
    SESSION ||--o{ RECOGNIZED_SIGN : contains
    SESSION ||--o{ SYMPTOM : captures
    SESSION ||--o{ CLARIFICATION_RESPONSE : includes
    SESSION ||--o{ CLINICAL_REPORT : produces
    SESSION ||--o{ EMERGENCY_ALERT : may_raise
    SESSION ||--o{ COMMUNICATION_LOG : records
    CLINICAL_REPORT }o--|| USER : reviewed_by

    USER {
        object_id _id
        string role
        string status
    }
    PATIENT {
        object_id _id
        string identifier
        object_id consent_ref
    }
    SESSION {
        object_id _id
        object_id patient_id
        array staff_ids
        string status
        string retention_policy
    }
    RECOGNIZED_SIGN {
        object_id _id
        object_id session_id
        string candidate_sign
        float confidence
        boolean confirmed
    }
    SYMPTOM {
        object_id _id
        object_id session_id
        object fields
        string confirmation_status
    }
    CLARIFICATION_RESPONSE {
        object_id _id
        object_id session_id
        string question
        string response
        boolean corrected
    }
    CLINICAL_REPORT {
        object_id _id
        object_id session_id
        object report
        string review_status
    }
    EMERGENCY_ALERT {
        object_id _id
        object_id session_id
        string rule_id
        string status
    }
    COMMUNICATION_LOG {
        object_id _id
        object_id session_id
        string actor
        string event_type
    }
```

MongoDB schema validation, TTL or retention jobs, indexes, backups, encryption, and audit controls require implementation-specific design.

## Frontend Design and User Experience

### Patient Kiosk

- large, high-contrast typography;
- full-size camera preview;
- frame and landmark tracking feedback;
- clear recognition status;
- visual clarification cards;
- large yes/no and correction controls;
- emergency help action;
- patient-confirmed summary review;
- captions and visual instructions;
- visible loading, failure, and retry states.

### Doctor Dashboard

- authorized patient session list;
- structured symptom summary;
- duration and severity;
- associated symptoms and history;
- pending clarification;
- recognition confidence;
- emergency flags;
- report review and finalization;
- communication event history.

### Navigation

A proposed patient flow may use `Start -> Consent -> Camera -> Recognition -> Clarification -> Confirmation -> Report`. A proposed staff flow may use `Login -> Dashboard -> Session -> Summary -> Review -> Communication`.

The final interface must support keyboard navigation, visible focus, screen-reader labels, browser zoom, readable contrast, and reduced motion. Clinical usability tests should include deaf and hard-of-hearing participants through appropriate consent and compensation arrangements.

## Medical Safety and Privacy

### Safety Principles

- No autonomous diagnosis.
- No emergency decision based only on recognition output.
- Patient confirmation is required before accepted clinical data.
- Low confidence requires human review or alternate input.
- Emergency rules require clinician approval and local procedure alignment.
- Qualified interpreters remain the appropriate option for complex or legally sensitive communication.
- The system must clearly identify itself as assistive and state limitations.

### Privacy Principles

- Request explicit consent for camera, microphone, and patient-data use.
- Minimize collected fields and avoid raw video unless a justified purpose is approved.
- Encrypt data in transit and use appropriate encryption at rest.
- Apply role-based access control and least privilege.
- Log access and clinically relevant changes.
- Define retention, deletion, backup, export, and incident procedures.
- Validate all external input and file types.
- Hide sensitive values in application logs and error responses.
- Provide secure secret storage and key rotation.

No HIPAA, DPDP Act, or other legal or regulatory compliance is claimed until a qualified review establishes applicable requirements and implementation evidence.

## Development Roadmap

| Phase | Work | Dependencies | Deliverables |
|---|---|---|---|
| 1. Foundation | Confirm scope, repository, frontend, backend, security and data model | Team decisions | Architecture, project setup, CI plan |
| 2. Computer vision | Camera capture, MediaPipe, frame quality, landmark extraction | Frontend and backend APIs | Testable landmark pipeline |
| 3. ISL recognition | Data licensing, preprocessing, sequence model, signer-independent evaluation | Valid dataset | Initial recognized sign set and evaluation report |
| 4. Medical intelligence | Constrained symptom fields, clarification, confirmation | Recognition vocabulary and clinical review | Structured intake prototype |
| 5. Communication | Speech transcription, simplification, visual output | Approved provider or model | Editable doctor-to-patient workflow |
| 6. Integration | Dashboard, reports, consent, emergency alerts | Earlier phases | End-to-end pilot |
| 7. Testing | Functional, model, security, accessibility and usability testing | Integrated application | Test evidence and risk register |
| 8. Deployment | Environments, HTTPS, monitoring, retention and operations | Completed security review | Controlled production or demonstration deployment |

## Team Responsibilities

| Role | Responsibilities |
|---|---|
| AI/ML Engineer | Dataset strategy, temporal model, evaluation, symptom and clarification model constraints |
| Computer Vision Engineer | MediaPipe integration, frame quality, normalization, landmark model integration |
| Backend Engineer | FastAPI, authentication, APIs, MongoDB, consent, reports and alerts |
| Frontend Engineer | Patient kiosk, accessible dashboard, speech and visual communication interfaces |
| Integration and Testing Engineer | End-to-end workflows, test automation, security and usability validation |

A 4–5 developer team can assign frontend and backend ownership first, while AI/ML and computer vision responsibilities may overlap until the team grows.

## Testing Strategy

No test suite or test command exists in the repository.

### Proposed Test Levels

- **Unit:** landmark utilities, feature normalization, field extraction, validation, and emergency rules.
- **API:** authentication, authorization, request validation, route behavior, and error responses.
- **Frontend:** consent, camera states, recognition feedback, confirmation, and dashboard interactions.
- **Computer vision:** lighting, blur, occlusion, camera position, frame quality, and landmark failures.
- **ISL model:** signer-independent splits, per-sign recall, confidence calibration, and failure analysis.
- **Security:** authorization, injection, abuse controls, secret handling, and audit logs.
- **Accessibility:** keyboard use, screen readers, contrast, zoom, captions, and reduced motion.
- **Integration:** patient-to-doctor and doctor-to-patient workflows.
- **End-to-end:** controlled full-session simulations with clinical stakeholders.

### Metrics

Metrics must be recorded against actual test data. The README does not invent results or thresholds.

Useful model metrics include per-class precision and recall, macro F1, signer-independent accuracy, confidence calibration, and inference latency. Clinical usability metrics should be based on real task completion and qualitative participant feedback.

## Deployment Strategy

The following steps are planned and not currently executable:

1. Separate development, test, and production environments.
2. Configure HTTPS and appropriate CORS rules.
3. Store secrets in a secret manager or deployment environment.
4. Configure MongoDB authentication, encryption, backups, and network restrictions.
5. Build and deploy the frontend and backend from version-controlled builds.
6. Deploy approved recognition and AI services with bounded resources.
7. Configure health checks and structured application logs.
8. Configure monitoring and alerting without logging sensitive payloads.
9. Define object-storage and data-retention policies.
10. Run security, model, usability, and clinical-safety checks before controlled rollout.

No Docker configuration, production health check, provider, or deployment command is currently available.

## Known Challenges and Future Scope

### Known Challenges

- signer and gesture variation;
- dynamic and continuous sign grammar;
- facial grammar and non-manual markers;
- lighting and camera placement;
- hand and face occlusion;
- ambiguous signs and confidence calibration;
- limited healthcare vocabulary;
- inference latency;
- medical safety and liability;
- consent and patient privacy;
- offline operation and network interruption.

### Future Scope

- broader licensed ISL vocabulary;
- additional Indian languages;
- improved signer-independent recognition;
- on-device recognition;
- qualified-interpreter connectivity;
- hospital or EHR integration after security and clinical approval;
- more detailed visual medical explanations;
- robust offline fallback;
- multilingual staff interfaces.

## References and Acknowledgements

### Official Technology References

- [Google MediaPipe Solutions](https://ai.google.dev/edge/mediapipe/solutions/guide)
- [OpenCV](https://opencv.org/)
- [PyTorch](https://pytorch.org/docs/stable/index.html)
- [FastAPI](https://fastapi.tiangolo.com/)
- [MongoDB Documentation](https://www.mongodb.com/docs/)
- [OpenAI Whisper](https://github.com/openai/whisper)
- [React](https://react.dev/learn)
- [Next.js](https://nextjs.org/docs)
- [Tailwind CSS](https://tailwindcss.com/docs)

### Research and Dataset References

- FDMSE-ISL: licensing, access, and publications must be verified before this project uses the dataset. Candidate literature can be identified through a [research search for FDMSE-ISL](https://arxiv.org/search/?query=FDMSE-ISL&searchtype=all).
- Indian Sign Language datasets and published ISL recognition research must be reviewed for licensing, provenance, signer diversity, vocabulary coverage, and medical relevance before use.

No dataset or research source is claimed to have been licensed or downloaded. Any future acknowledgements should include exact dataset names, versions, authors, licenses, and access dates.

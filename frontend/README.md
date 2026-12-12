# SIGNAL CARE frontend

The React/Vite app provides a public landing page, a patient-led kiosk, and a doctor workspace backed by the FastAPI API.

## Run locally

Requirements: Node.js 20 or newer and the backend dependencies described in `backend/README.md`.

From the repository root in PowerShell:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open the Vite URL printed in the terminal. The default API URL is `http://localhost:8000`. Configure `VITE_API_BASE_URL` in `frontend/.env` when the backend runs elsewhere. `VITE_DEMO_MODE` enables the development-only doctor demo entry; production doctor access requires a backend bearer token.

Start the backend separately using its README instructions. The browser will display API errors when the backend is unavailable; the doctor workspace does not substitute sample records or statistics.

## Checks

```powershell
npm test
npm run typecheck
npm run build
```

## Prototype and privacy notes

- Patient sessions are explicitly marked synthetic by the kiosk. This is a prototype, not a clinically validated system or a substitute for emergency care.
- Camera access is optional and requires a separate user action. Frames stay in the browser; structured symptom details and their confirmation status may be sent to the API. Unconfirmed details remain identified as unconfirmed, and camera video is never uploaded. Tap input remains available if recognition is not usable.
- The recognition package uses an experimental model and is loaded only after the user requests camera recognition. The app expects `artifacts/models/sign_classifier_pruned_int8.onnx`; absence of that model is reported rather than silently simulated.
- The app shell may be cached for offline access. Clinical API responses are not cached. Structured patient events can be held in IndexedDB and synchronized when connectivity returns; they remain on that browser until synchronized or cleared by the user.
- Doctor transcript fallback is typed text or browser speech recognition. Gnani and FeatherlessAI availability is shown from the backend and is not represented as a successful live integration.

from __future__ import annotations

from typing import Any


class ReportBuilder:
    @staticmethod
    def build(session: dict[str, Any], slots: list[dict[str, Any]], rule_result: dict[str, Any]) -> dict[str, Any]:
        confirmed = [slot for slot in slots if slot.get("confirmed") is True]
        unconfirmed = [slot for slot in slots if slot.get("confirmed") is not True]
        confirmed_summary = {
            "symptoms": [slot for slot in confirmed if slot.get("name") in {"symptom", "sign"}],
            "location": next((s["value"] for s in confirmed if s["name"] == "location"), None),
            "severity": next((s["value"] for s in confirmed if s["name"] == "severity"), None),
            "duration": next((s["value"] for s in confirmed if s["name"] == "duration"), None),
            "associatedSymptoms": [s for s in confirmed if s["name"] == "associated_symptom"],
            "history": [s for s in confirmed if s["name"] in {"history", "allergy", "medication"}],
        }
        return {
            "sessionId": session["id"],
            "patientId": session.get("patientId"),
            "confirmedClinicalSummary": confirmed_summary,
            "unconfirmedInformation": unconfirmed,
            "communicationProvenance": [
                {
                    "name": slot["name"],
                    "source": slot["source"],
                    "confidence": slot.get("confidence"),
                    "ts": slot["ts"],
                }
                for slot in confirmed
            ],
            "emergencyFlags": {
                "matchedRuleIds": rule_result["fired"],
                "severity": rule_result["level"],
                "rulesVersion": rule_result["version"],
                "clinicianReviewed": rule_result["clinicianReviewed"],
                "draftNotice": "Draft rules pending clinician review",
            },
            "pendingQuestions": [],
            "reviewStatus": "draft",
            "disclaimer": "Clinical intake aid, not a medical diagnosis.",
        }

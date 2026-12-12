from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.services.transcript_parser import TranscriptParser
from app.services.instruction_validator import InstructionValidator
from app.core.config import get_settings
from app.integrations.featherless.provider import FeatherlessProvider, FeatherlessUnavailable


class InstructionService:
    def __init__(self, store):
        self.store = store
        self.parser = TranscriptParser()
        self.validator = InstructionValidator()

    async def draft(self, session_id: str, transcript: str, provider: str = "rules") -> dict[str, Any]:
        cards = self.parser.parse(transcript)
        provider_status = "rules"
        if provider == "llm":
            settings = get_settings()
            llm = FeatherlessProvider(
                settings.featherless_api_key,
                settings.featherless_base_url,
                settings.featherless_model,
                settings.provider_timeout_seconds,
                settings.provider_retry_limit,
            )
            try:
                result = await llm.draft_cards(transcript)
                llm_cards = result["cards"]
                if isinstance(llm_cards, list) and llm_cards:
                    cards = []
                    for raw_card in llm_cards:
                        cards.append({
                            "type": str(raw_card.get("type", "GENERAL")).upper(),
                            "params": raw_card.get("params", {}),
                            "sourceSpan": raw_card.get("sourceSpan", transcript),
                            "validated": False,
                            "doctorApproved": False,
                        })
                    provider_status = "llm"
            except (FeatherlessUnavailable, Exception):
                provider_status = "rules"
        validated = True
        for card in cards:
            ok, reasons = self.validator.validate(card, transcript)
            card["validated"] = ok
            card["validationReasons"] = reasons
            card["provider"] = provider_status
            card["id"] = str(uuid4())
            card["sessionId"] = session_id
            card["doctorApproved"] = False
            card["deliveryStatus"] = "draft"
            card["createdAt"] = datetime.now(timezone.utc)
            validated = validated and ok
            await self.store.collection("instruction_cards").insert_one(card)
        return {
            "cards": cards,
            "validated": validated,
            "verify_manually": not validated,
        }

    async def approve(self, session_id: str, card_id: str) -> dict[str, Any]:
        card = await self.store.collection("instruction_cards").find_one({"id": card_id, "sessionId": session_id})
        if not card:
            raise KeyError("Instruction card not found")
        if not card.get("validated"):
            raise ValueError("Only validated cards may be approved")
        await self.store.collection("instruction_cards").update_one(
            {"id": card_id, "sessionId": session_id},
            {"$set": {"doctorApproved": True, "deliveryStatus": "approved", "approvedAt": datetime.now(timezone.utc)}},
        )
        return await self.store.collection("instruction_cards").find_one({"id": card_id, "sessionId": session_id})

    async def acknowledge(self, session_id: str, card_id: str, status: str) -> dict[str, Any]:
        card = await self.store.collection("instruction_cards").find_one({"id": card_id, "sessionId": session_id})
        if not card:
            raise KeyError("Instruction card not found")
        if not card.get("doctorApproved"):
            raise ValueError("Card has not been approved")
        update = {
            "acknowledgementStatus": status,
            "acknowledgedAt": datetime.now(timezone.utc),
            "deliveryStatus": "acknowledged" if status == "understood" else "pending_repeat",
        }
        await self.store.collection("instruction_cards").update_one(
            {"id": card_id, "sessionId": session_id}, {"$set": update}
        )
        return await self.store.collection("instruction_cards").find_one({"id": card_id, "sessionId": session_id})

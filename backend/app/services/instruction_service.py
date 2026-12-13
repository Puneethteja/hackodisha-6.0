from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi.encoders import jsonable_encoder

from app.core.config import get_settings
from app.core.exceptions import SignalCareError
from app.integrations.featherless.provider import FeatherlessProvider, FeatherlessUnavailable
from app.models.documents import ensure_utc, ttl_expiry
from app.repositories import InstructionRepository
from app.services.audit_service import AuditService
from app.services.event_service import EventService
from app.services.instruction_validator import InstructionValidator
from app.services.session_service import SessionService
from app.services.transcript_parser import TranscriptParser


class InstructionService:
    def __init__(self, store):
        self.store = store
        self.repo = InstructionRepository(store)
        self.sessions = SessionService(store)
        self.events = EventService(store)
        self.audit = AuditService(store)
        self.parser = TranscriptParser()
        self.validator = InstructionValidator()

    async def list_cards(self, session_id: str, *, role: str = "doctor") -> list[dict[str, Any]]:
        await self.sessions.require_active(session_id, allow_closed=True)
        cards = await self.repo.get_by_session(session_id, sort_by="createdAt", direction=1, limit=500)
        if role == "patient":
            cards = [card for card in cards if card.get("doctorApproved") is True]
        return cards

    async def draft(
        self,
        session_id: str,
        transcript: str,
        provider: str = "rules",
        context: dict[str, Any] | None = None,
        *,
        actor_role: str = "doctor",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=False)
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24)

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
                result = await llm.draft_cards(transcript, context=context)
                llm_cards = result.get("cards")
                if isinstance(llm_cards, list) and llm_cards:
                    cards = [
                        {
                            "type": str(raw_card.get("type", "GENERAL")).upper(),
                            "params": raw_card.get("params", {}),
                            "sourceSpan": raw_card.get("sourceSpan", transcript),
                            "validated": False,
                            "doctorApproved": False,
                        }
                        for raw_card in llm_cards
                        if isinstance(raw_card, dict)
                    ] or cards
                    if cards and all("provider" not in c for c in cards):
                        provider_status = "llm"
            except (FeatherlessUnavailable, Exception):
                provider_status = "rules"

        all_validated = True
        now = datetime.now(timezone.utc)
        persisted_cards: list[dict[str, Any]] = []
        for card in cards:
            ok, reasons = self.validator.validate(card, transcript)
            doc = {
                **card,
                "id": str(uuid4()),
                "sessionId": session_id,
                "validated": ok,
                "validationReasons": reasons,
                "verify_manually": not ok,
                "provider": provider_status,
                "doctorApproved": False,
                "approvedBy": None,
                "approvedAt": None,
                "deliveryStatus": "draft",
                "createdAt": now,
                "expiresAt": expires_at,
            }
            created = await self.repo.create(doc)
            created.pop("expiresAt", None)
            persisted_cards.append(created)
            all_validated = all_validated and ok

        await self.audit.record(
            action="instructions.drafted",
            resource_type="instruction_card",
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"provider": provider_status, "count": len(persisted_cards), "validated": all_validated},
        )
        return {
            "cards": persisted_cards,
            "validated": all_validated,
            "verify_manually": not all_validated,
        }

    async def approve(
        self,
        session_id: str,
        card_id: str,
        *,
        actor_role: str = "doctor",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=False)
        card = await self.repo.get_by_id(card_id, session_id=session_id)
        if not card:
            raise SignalCareError(404, "CARD_NOT_FOUND", "Instruction card not found")
        if not card.get("validated"):
            raise SignalCareError(422, "CARD_NOT_VALIDATED", "Only validated cards may be approved")
        now = datetime.now(timezone.utc)
        updated = await self.repo.update(
            card_id,
            {
                "doctorApproved": True,
                "approvedBy": actor_id or actor_role,
                "approvedAt": now,
                "deliveryStatus": "approved",
            },
            session_id=session_id,
        )
        await self.audit.record(
            action="instruction.approved",
            resource_type="instruction_card",
            resource_id=card_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
        )
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24, now)
        await self.events.publish_server_event(
            session_id,
            "instruction.approved",
            {"cardId": card_id, "card": jsonable_encoder(updated)},
            expires_at=expires_at,
        )
        return updated or card

    async def acknowledge(
        self,
        session_id: str,
        card_id: str,
        status: str,
        *,
        actor_role: str = "patient",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=False)
        card = await self.repo.get_by_id(card_id, session_id=session_id)
        if not card:
            raise SignalCareError(404, "CARD_NOT_FOUND", "Instruction card not found")
        if not card.get("doctorApproved"):
            raise SignalCareError(422, "CARD_NOT_APPROVED", "Card has not been approved")
        now = datetime.now(timezone.utc)
        delivery_status = "acknowledged" if status == "understood" else "pending_repeat"
        updated = await self.repo.update(
            card_id,
            {
                "acknowledgementStatus": status,
                "acknowledgedAt": now,
                "deliveryStatus": delivery_status,
            },
            session_id=session_id,
        )
        await self.audit.record(
            action="instruction.acknowledged",
            resource_type="instruction_card",
            resource_id=card_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"status": status, "deliveryStatus": delivery_status},
        )
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24, now)
        await self.events.publish_server_event(
            session_id,
            "instruction.acknowledged",
            {"cardId": card_id, "status": status, "deliveryStatus": delivery_status, "acknowledgedAt": now.isoformat()},
            expires_at=expires_at,
        )
        return updated or card

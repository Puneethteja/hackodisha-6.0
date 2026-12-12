import asyncio

import pytest

from app.integrations.gnani.provider import GnaniProvider, GnaniUnavailable
from app.integrations.featherless.provider import FeatherlessProvider, FeatherlessUnavailable
from app.integrations.adaption.provider import AdaptionProvider


def test_missing_gnani_credentials_are_blocked():
    provider = GnaniProvider("", "", 0.1)
    with pytest.raises(GnaniUnavailable):
        asyncio.run(provider.transcribe_chunk("session", b"synthetic"))


def test_missing_featherless_credentials_fall_back():
    provider = FeatherlessProvider("", "", "", 0.1, 1)
    with pytest.raises(FeatherlessUnavailable):
        asyncio.run(provider.draft_cards("Take one tablet."))


def test_adaption_interface_is_text_only_and_synthetic():
    status = AdaptionProvider("", "").status()
    assert status["textOnly"] is True
    assert status["synthetic"] is True
    assert "sign recognition" in status["prohibited"]

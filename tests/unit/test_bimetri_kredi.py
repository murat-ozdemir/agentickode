# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch: a credit-only model (Fable on Pro) does not start while credits cannot pay."""

from unittest.mock import AsyncMock, patch

from backend.models import AgentQuotaAccount
from backend.worker.flow._bimetri_kredi import credit_block

_OFF = {
    "enabled": False,
    "used": 0.0,
    "limit": 5.0,
    "disabled_reason": "out_of_credits",
    "can_pay": False,
    "limit_reached": False,
}
_ON = {"enabled": True, "used": 1.0, "limit": 5.0, "can_pay": None, "limit_reached": False}
_FABLE = "claude-fable-5-2"


async def _account(db_session, credits, plan="pro", server_id=2, provider="claude"):
    account = AgentQuotaAccount(
        provider=provider,
        account_key=f"{provider}-acc",
        plan=plan,
        windows=[],
        credits=credits,
        workers=[{"server_id": server_id, "server_name": "worker-1", "user": "coder"}],
    )
    db_session.add(account)
    await db_session.commit()
    return account


def _collect(side_effect=None):
    return patch(
        "backend.services.bimetri_agent_quota.service.collect",
        AsyncMock(side_effect=side_effect),
    )


class TestCreditBlock:
    async def test_fable_on_pro_with_credits_off_is_stopped(self, db_session):
        await _account(db_session, _OFF)
        with _collect() as collect:
            reason = await credit_block(db_session, 2, "claude", _FABLE)
        collect.assert_awaited_once()  # re-read before failing: credits may have been added
        assert reason is not None
        assert reason.startswith("Model kullanım kredisi istiyor (claude): ")
        assert "out_of_credits" in reason and _FABLE in reason

    async def test_fresh_reading_with_credits_back_lets_it_start(self, db_session):
        account = await _account(db_session, _OFF)

        async def credits_added(session):
            account.credits = _ON
            await session.commit()

        with _collect(credits_added):
            assert await credit_block(db_session, 2, "claude", _FABLE) is None

    async def test_failed_refresh_falls_back_to_the_stored_state(self, db_session):
        await _account(db_session, _OFF)
        with _collect(RuntimeError("ssh down")):
            assert await credit_block(db_session, 2, "claude", _FABLE) is not None

    async def test_spend_cap_reached_also_stops(self, db_session):
        await _account(db_session, {**_ON, "limit_reached": True})
        with _collect():
            reason = await credit_block(db_session, 2, "claude", _FABLE)
        assert reason is not None and "harcama tavanı doldu" in reason

    async def test_credits_on_lets_fable_start_without_probing(self, db_session):
        await _account(db_session, _ON)
        with _collect() as collect:
            assert await credit_block(db_session, 2, "claude", _FABLE) is None
        collect.assert_not_awaited()

    async def test_other_models_are_not_blocked(self, db_session):
        await _account(db_session, _OFF)
        with _collect():
            assert await credit_block(db_session, 2, "claude", "claude-opus-5-5") is None
            assert await credit_block(db_session, 2, "claude", None) is None

    async def test_plans_other_than_pro_are_not_blocked(self, db_session):
        await _account(db_session, _OFF, plan="max")
        with _collect():
            assert await credit_block(db_session, 2, "claude", _FABLE) is None

    async def test_no_credit_data_is_unknown_not_a_block(self, db_session):
        await _account(db_session, None)
        with _collect():
            assert await credit_block(db_session, 2, "claude", _FABLE) is None

    async def test_codex_runs_and_other_servers_are_not_checked(self, db_session):
        await _account(db_session, _OFF)
        with _collect():
            assert await credit_block(db_session, 2, "codex", _FABLE) is None
            assert await credit_block(db_session, 3, "claude", _FABLE) is None
            assert await credit_block(db_session, None, "claude", _FABLE) is None

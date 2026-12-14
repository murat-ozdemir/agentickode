# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri patch: stop a run before the agent call when its model can only run on usage
credits and the server's Claude account reports that credits cannot pay.

Waiting does not help (credits do not come back on their own), so the run fails with the
credit reason instead of being held pending. Fable on Pro is the only known credit-only case;
other plans are not blocked because their model access is not known here.
"""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import AgentQuotaAccount
from backend.repositories.agent_quota_repo import AgentQuotaRepository
from backend.worker.phases._bimetri_hata import KREDI_ONEK

logger = logging.getLogger("agentickode.bimetri_kredi")

# plan -> model name fragments that run only on usage credits on that plan
CREDIT_ONLY_MODELS = {"pro": ("fable",)}


def _credit_only(plan: str | None, model: str | None) -> bool:
    fragments = CREDIT_ONLY_MODELS.get((plan or "").lower(), ())
    return bool(model) and any(f in model.lower() for f in fragments)  # type: ignore[union-attr]


def _cannot_pay(credits: dict | None) -> bool:
    """Only explicit signs count; no credit data at all is unknown, not a block."""
    if not credits:
        return False
    if credits.get("can_pay") is False or credits.get("limit_reached"):
        return True
    return not credits.get("enabled") and bool(credits.get("disabled_reason"))


async def _account(session: AsyncSession, server_id: int) -> AgentQuotaAccount | None:
    for account in await AgentQuotaRepository(session).list_all():
        if account.provider != "claude":
            continue
        if any(w.get("server_id") == server_id for w in account.workers or []):
            return account
    return None


def _blocked(account: AgentQuotaAccount | None, model: str | None) -> bool:
    return (
        account is not None and _credit_only(account.plan, model) and _cannot_pay(account.credits)
    )


async def _refresh(session: AsyncSession) -> None:
    """Credits may have been added since the last poll: read the accounts again."""
    from backend.services.bimetri_agent_quota import service

    try:
        await service.collect(session)
    except Exception:
        logger.exception("Quota refresh before the credit check failed; using stored state")


async def credit_block(
    session: AsyncSession, server_id: int | None, agent: str | None, model: str | None
) -> str | None:
    """The failure reason when the run must not start; None when it may."""
    if agent != "claude" or not server_id:
        return None
    if not _blocked(await _account(session, server_id), model):
        return None
    await _refresh(session)
    account = await _account(session, server_id)
    if not _blocked(account, model) or account is None:
        return None
    credits = account.credits or {}
    reason = credits.get("disabled_reason") or (
        "harcama tavanı doldu" if credits.get("limit_reached") else "ödeyemiyor"
    )
    return (
        f"{KREDI_ONEK} (claude): {model} {account.plan} planında yalnız kullanım kredisiyle "
        f"çalışır, hesabın kredisi kapalı ({reason}). Koşu ajan çağrılmadan durduruldu."
    )

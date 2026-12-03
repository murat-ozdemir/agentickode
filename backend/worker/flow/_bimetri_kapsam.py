# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: inceleme ve duzeltme kosularina bagli issue (kapsam) ve kapsam kurallari.

pr_review akisi yalnizca PR diff'ini gorur; issue'da istenen ya da yasaklanan seyler
(ornegin "mevcut koda baglama") bilinmeyince kusur sayilir, duzeltme ajani da kapsam
disi dosyalari degistirir. Issue Gitea'dan okunur; okunamazsa yalnizca kurallar eklenir.

Kapsami PR'da insanin yazdigi istekler de genisletir (ornek: "bir de .env.example ekle").
pr_fetch yalnizca resmi incelemeleri (/pulls/N/reviews) alir, PR yorumlari incelemeye
hic gitmez; bu yuzden insan yorumlari (bot ve yalniz komut olanlar haric) ayrica eklenir.
PR dalina insanin attigi commit'ler de ayni agirlikta eklenir (_bimetri_human_commits).
"""

import contextlib
import re

from sqlalchemy.ext.asyncio import AsyncSession

from backend.models import TaskRun
from backend.worker.flow._bimetri_agent_rules import OPEN_QUESTION_RULES
from backend.worker.flow._bimetri_kapsam_rules import (
    FIX_SCOPE_RULES,
    REVIEW_SCOPE_RULES,
    TEST_SCOPE_RULES,
)
from backend.worker.phases._bimetri_human_commits_io import human_commits_eki

_CLOSES_RX = re.compile(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)")
_GOVDE_SINIRI = 6000
_YORUM_SINIRI = 1500
_YORUMLAR_SINIRI = 5000


def _issue_no(run: TaskRun) -> int | None:
    meta = run.task_source_meta or {}
    if meta.get("issue_number"):
        return int(meta["issue_number"])
    m = _CLOSES_RX.search(run.description or "")
    return int(m.group(1)) if m else None


async def _issue_oku(run: TaskRun, session: AsyncSession, n: int) -> dict | None:
    from backend.services.git import get_git_provider
    from backend.services.http_client import get_http_client
    from backend.worker.phases._helpers import get_project_token

    gp = get_git_provider(
        "gitea", get_http_client(), access_token=await get_project_token(run, session)
    )
    r = await gp._client.get(
        f"{gp._base_url}/api/v1/repos/{run.repo_owner}/{run.repo_name}/issues/{n}",
        headers=gp._headers(),
        timeout=30.0,
    )
    return r.json() if r.status_code == 200 else None


async def _pr_yorumlari(run: TaskRun, session: AsyncSession, n: int) -> tuple[list, str]:
    """PR'in (issue) yorumlari ve botun login'i."""
    from backend.services.git import get_git_provider
    from backend.services.http_client import get_http_client
    from backend.worker.phases._bimetri_oto import bot_login
    from backend.worker.phases._helpers import get_project_token

    gp = get_git_provider(
        "gitea", get_http_client(), access_token=await get_project_token(run, session)
    )
    r = await gp._client.get(
        f"{gp._base_url}/api/v1/repos/{run.repo_owner}/{run.repo_name}/issues/{n}/comments",
        headers=gp._headers(),
        params={"limit": 50},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json(), await bot_login(gp)


def _insan_istekleri(yorumlar: list, bot: str) -> str:
    """Botun olmayan ve yalniz komut (review/tekrar/devam) olmayan yorumlar, eskiden yeniye."""
    from backend.api._bimetri_komut import komut_ayikla

    satirlar, toplam = [], 0
    for c in yorumlar:
        login = (c.get("user") or {}).get("login", "")
        govde = (c.get("body") or "").strip()
        komut, kalan = komut_ayikla(govde)
        if not govde or login == bot or (komut != "duzelt" and not kalan):
            continue
        if len(govde) > _YORUM_SINIRI:
            govde = govde[:_YORUM_SINIRI] + " [...]"
        satir = f"- {login} ({(c.get('created_at') or '')[:16]}): {govde}"
        if toplam + len(satir) > _YORUMLAR_SINIRI:
            break
        satirlar.append(satir)
        toplam += len(satir)
    return "\n".join(satirlar)


async def _istekler_eki(run: TaskRun, session: AsyncSession) -> str:
    pr = (run.task_source_meta or {}).get("pr_number")
    if not pr or run.git_provider != "gitea":
        return ""
    try:
        metin = _insan_istekleri(*await _pr_yorumlari(run, session, int(pr)))
    except Exception:
        return ""
    if not metin:
        return ""
    return f"\n\n## PR'da insanın istekleri (PR #{pr} yorumları; kapsamın parçası)\n\n{metin}\n"


async def kapsam_eki(run: TaskRun, session: AsyncSession, tur: str) -> str:
    """Prompt'a eklenecek bagli issue bolumu + kurallar. tur: 'inceleme' | 'test' | 'duzeltme'."""
    if tur == "inceleme":
        kurallar = REVIEW_SCOPE_RULES
    elif tur == "test":
        kurallar = TEST_SCOPE_RULES
    else:
        kurallar = FIX_SCOPE_RULES.replace("{base}", run.default_branch or "main")
    kurallar += OPEN_QUESTION_RULES
    n = _issue_no(run)
    issue, hata = None, "Gitea'da okunamadi"
    if n and run.git_provider == "gitea":
        try:
            issue = await _issue_oku(run, session, n)
        except Exception as exc:
            issue, hata = None, exc
    durum = (
        f"Bağlı issue #{n} prompt'a eklendi" if issue else f"Bağlı issue eklenmedi (#{n}, {hata})"
    )
    with contextlib.suppress(Exception):
        from backend.worker.broadcaster import broadcaster

        await broadcaster.log(run.id, durum, phase="agent")
    istekler = await _istekler_eki(run, session)
    if tur in ("inceleme", "duzeltme"):
        istekler += await human_commits_eki(run, session)
    if not issue:
        return istekler + kurallar
    govde = (issue.get("body") or "").strip()[:_GOVDE_SINIRI]
    return (
        f"\n\n## Bağlı issue #{n}: {issue.get('title', '')}\n\n{govde or '(açıklama yok)'}\n"
        + istekler
        + kurallar
    )

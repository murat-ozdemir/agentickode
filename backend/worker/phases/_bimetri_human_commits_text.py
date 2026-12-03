# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: insan commit'lerinin prompt bolumu ve koruma (on-hold) PR yorumu."""

from __future__ import annotations

from backend.worker.phases._bimetri_human_commits import AGENT_COMMIT_EMAIL, HumanCommit, Touch

_MAX_COMMITS = 30
_MAX_FILES = 30
_MAX_TOUCHES = 10
_SECTION_LIMIT = 5000

HUMAN_COMMITS_UNREADABLE = (
    "\n\n## PR dalındaki insan commit'leri\n\n"
    "PR commit'leri okunamadı; PR dalında insan commit'i olmadığını varsayma. Bir değişikliği "
    "geri almadan önce `git log` ile yazarını kontrol et: yazar e-postası "
    f"`{AGENT_COMMIT_EMAIL}` değilse o commit insanındır.\n"
)


def human_commits_section(commits: list[HumanCommit], pr: int | str) -> str:
    """Prompt'a eklenecek 'PR dalindaki insan commit'leri' bolumu (yoksa bos)."""
    if not commits:
        return ""
    lines, total = [], 0
    for c in commits[:_MAX_COMMITS]:
        files = ", ".join(f"`{f}`" for f in c.files[:_MAX_FILES])
        if len(c.files) > _MAX_FILES:
            files += f" (+{len(c.files) - _MAX_FILES} dosya)"
        date = f", {c.date}" if c.date else ""
        line = f"- `{c.sha[:10]}` {c.author}{date}: {c.subject}" + (
            f"\n  Dosyalar: {files}" if files else ""
        )
        if total + len(line) > _SECTION_LIMIT:
            lines.append("- (liste kırpıldı)")
            break
        lines.append(line)
        total += len(line)
    return (
        f"\n\n## PR dalındaki insan commit'leri (PR #{pr}; kapsamın parçası, PR yorumlarıyla "
        "aynı ağırlıkta)\n\n"
        "Bu commit'leri AgenticKode değil bir insan attı; değişiklikleri insanın isteğidir.\n\n"
        + "\n".join(lines)
        + "\n"
    )


def _touch_line(t: Touch) -> str:
    no, kind, text = t
    if kind == "ikili":
        return "  (ikili dosya: düzeltme bu dosyayı değiştiriyor)"
    return f"{kind} {no}: {text[:200]}"


def _hits_block(hits: list[tuple[HumanCommit, dict[str, list[Touch]]]]) -> str:
    parts = []
    for c, files in hits:
        body = []
        for path, touches in list(files.items())[:20]:
            body.append(path)
            body.extend(_touch_line(t) for t in touches[:_MAX_TOUCHES])
            if len(touches) > _MAX_TOUCHES:
                body.append(f"  (+{len(touches) - _MAX_TOUCHES} satır)")
        parts.append(
            f"**`{c.sha}`** {c.author}: {c.subject}\n\n```diff\n" + "\n".join(body) + "\n```"
        )
    return "\n\n".join(parts)


def guard_comment(
    hits: list[tuple[HumanCommit, dict[str, list[Touch]]]],
    pr_branch: str,
    held_branch: str | None,
    base_sha: str = "",
) -> str:
    """Koruma tetiklendiginde PR yorumuna eklenecek ayrinti ve devam adimlari."""
    text = (
        "\n\n### Dokunulan insan commit'leri\n\n"
        "`-` satırı: insanın eklediği satırı düzeltme siliyor ya da değiştiriyor (PR dalındaki "
        "satır numarası). `+` satırı: insanın sildiği satırı düzeltme geri ekliyor "
        "(düzeltilmiş dosyadaki satır numarası).\n\n" + _hits_block(hits) + "\n\n### Devam\n\n"
    )
    if not held_branch:
        return text + (
            "Düzeltme PR dalına **push edilmedi** ve yan dala da kaydedilemedi; yalnız yukarıdaki "
            "ajan özeti kaldı. `status/on-hold`'u kaldır; yeniden düzeltme istiyorsan "
            "`@agentickode` yorumu yaz."
        )
    return text + (
        f"Düzeltme PR dalına (`{pr_branch}`) **push edilmedi**; `{held_branch}` dalında bekliyor "
        f"(taban: `{base_sha[:10]}`). İnsanın değişikliği PR dalında yerinde. Zincir durdu "
        "(`status/on-hold`).\n\n"
        "**Düzeltmeyi uygulamak için** (insan commit'lerine dokunmasını onaylıyorsan):\n\n"
        "```bash\n"
        f"git fetch origin {pr_branch} {held_branch}\n"
        f"git checkout {pr_branch}\n"
        f"git cherry-pick {base_sha}..origin/{held_branch}\n"
        f"git push origin {pr_branch}\n"
        f"git push origin --delete {held_branch}\n"
        "```\n\n"
        "Sonra `status/on-hold`'u kaldır; teste göndermek için `ai-test`, incelemeye göndermek "
        "için `ai-review` koy.\n\n"
        "**Reddetmek için:** `git push origin --delete "
        f"{held_branch}` ile bekleyen dalı sil ve `status/on-hold`'u kaldır; başka bir düzeltme "
        "istiyorsan `@agentickode` yorumu yaz."
    )

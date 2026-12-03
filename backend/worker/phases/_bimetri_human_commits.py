# Copyright (c) 2026 Mechemsi. All rights reserved.
# Licensed under AGPLv3. See LICENSE file.
# Commercial licensing: info@mechemsi.com

"""bimetri yamasi: PR dalindaki insan commit'leri (AgenticKode disi yazarli commit'ler).

Bir insanin PR dalina dogrudan attigi commit, PR yorumundaki istek kadar baglayicidir.
Inceleme ve duzeltme kosularina bu commit'ler baglam olarak verilir; duzeltme push'undan
once de duzeltmenin bu commit'lerin satirlarini geri alip almadigi denetlenir.

Ajan kimligi: is ortamlarinin global git ayari ve finalization commit'i
``agentickode@localhost`` e-postasini kullanir (worker_user_service, finalization);
Gitea API'sinde ayrica botun kullanici adi (``/api/v1/user``) karsilastirilir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

AGENT_COMMIT_EMAIL = "agentickode@localhost"

_MAX_COMMITS = 30
_ALNUM_RX = re.compile(r"\w", re.UNICODE)

# git log alan ayirici (%x1f) ile: sha, e-posta, ad, konu
LOG_FORMAT = "%H%x1f%ae%x1f%an%x1f%s"


def is_agent_commit(email: str | None, login: str | None = None, bot: str | None = None) -> bool:
    """Commit AgenticKode'un kendi kimligiyle mi atilmis."""
    if (email or "").strip().lower() == AGENT_COMMIT_EMAIL:
        return True
    return bool(bot) and (login or "") == bot


@dataclass
class HumanCommit:
    sha: str
    author: str
    subject: str
    date: str = ""
    files: list[str] = field(default_factory=list)


def human_commits_from_api(commits: list, bot: str = "") -> list[HumanCommit]:
    """Gitea /pulls/{n}/commits yanitindan insan commit'leri (merge commit'ler haric)."""
    out: list[HumanCommit] = []
    for c in commits or []:
        if len(c.get("parents") or []) > 1:
            continue
        info = c.get("commit") or {}
        author = info.get("author") or {}
        login = (c.get("author") or {}).get("login") or ""
        if is_agent_commit(author.get("email"), login, bot):
            continue
        out.append(
            HumanCommit(
                sha=c.get("sha") or "",
                author=author.get("name") or login or "?",
                subject=((info.get("message") or "").strip().splitlines() or [""])[0][:200],
                date=(author.get("date") or "")[:16],
                files=[f.get("filename") or "" for f in (c.get("files") or [])],
            )
        )
    return out


def human_commits_from_log(log: str) -> list[HumanCommit]:
    """``git log --no-merges --format=LOG_FORMAT`` ciktisindan insan commit'leri."""
    out: list[HumanCommit] = []
    for line in log.splitlines():
        parts = line.split("\x1f")
        if len(parts) < 4 or not parts[0].strip():
            continue
        sha, email, name, subject = parts[0].strip(), parts[1], parts[2], parts[3]
        if is_agent_commit(email):
            continue
        out.append(HumanCommit(sha=sha, author=name or "?", subject=subject[:200]))
    return out[:_MAX_COMMITS]


@dataclass
class FileDiff:
    """Dosyanin eklenen/silinen satirlari: normallestirilmis satir -> ilk satir numarasi."""

    added: dict[str, int] = field(default_factory=dict)
    removed: dict[str, int] = field(default_factory=dict)
    binary: bool = False


# (satir no, tur, satir): "-" insanin ekledigi satiri duzeltme siliyor/degistiriyor,
# "+" insanin sildigi satiri duzeltme geri ekliyor, "ikili" ikili dosyaya dokunus
Touch = tuple[int | None, str, str]
_HUNK_RX = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _norm(line: str) -> str | None:
    """Karsilastirma icin satir; harf/rakam icermeyen satirlar (}, bos) yok sayilir."""
    s = line.strip()
    return s if _ALNUM_RX.search(s) else None


def _header_path(rest: str) -> str:
    """'a/P b/P' (--no-renames ile iki yol ayni) -> P."""
    if rest.startswith("a/") and len(rest) >= 5:
        return rest[2 : 2 + (len(rest) - 5) // 2]
    return rest


def parse_diff(text: str) -> dict[str, FileDiff]:
    """``-U0 --no-renames`` diff/show ciktisini dosya basina eklenen/silinen satirlara ayirir."""
    files: dict[str, FileDiff] = {}
    cur: FileDiff | None = None
    old_no = new_no = 0
    in_hunk = False
    for line in text.splitlines():
        if line.startswith("diff --git "):
            cur = files.setdefault(_header_path(line[len("diff --git ") :]), FileDiff())
            in_hunk = False
            continue
        if cur is None:
            continue
        if m := _HUNK_RX.match(line):
            in_hunk, old_no, new_no = True, int(m.group(1)), int(m.group(2))
            continue
        if not in_hunk:
            if line.startswith("Binary files ") or line.startswith("GIT binary patch"):
                cur.binary = True
            continue
        if line.startswith("+"):
            if (n := _norm(line[1:])) is not None:
                cur.added.setdefault(n, new_no)
            new_no += 1
        elif line.startswith("-"):
            if (n := _norm(line[1:])) is not None:
                cur.removed.setdefault(n, old_no)
            old_no += 1
    return files


def reverted_lines(human: dict[str, FileDiff], fix: dict[str, FileDiff]) -> dict[str, list[Touch]]:
    """Duzeltmenin insan commit'inden gelen satirlari geri aldigi/degistirdigi yerler.

    Satir numarasi: "-" icin PR dalindaki (duzeltme oncesi), "+" icin duzeltilmis dosyadaki.
    """
    out: dict[str, list[Touch]] = {}
    for path in sorted(human):
        h, f = human[path], fix.get(path)
        if f is None:
            continue
        if h.binary or f.binary:
            out[path] = [(None, "ikili", "")]
            continue
        touches: list[Touch] = [(f.removed[x], "-", x) for x in h.added if x in f.removed]
        touches += [(f.added[x], "+", x) for x in h.removed if x in f.added]
        if touches:
            out[path] = sorted(touches, key=lambda t: (t[0] or 0, t[1]))
    return out

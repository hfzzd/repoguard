"""Kumpulan pola rahasia yang dipindai RepoGuard.

Setiap pola punya nama, ekspresi reguler, deskripsi Bahasa Indonesia,
dan tingkat keparahan ("tinggi" atau "sedang"). Pola ditulis konservatif:
lebih baik melewatkan satu rahasia eksotis daripada berteriak pada setiap
string panjang yang tidak bersalah — itu urusan detektor entropi di
``pemindai.py``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Pola:
    """Satu pola rahasia."""

    nama: str
    regex: str
    deskripsi: str
    tingkat: str = "tinggi"

    def kompilasi(self) -> "re.Pattern[str]":
        return re.compile(self.regex)


POLA_RAHASIA: tuple[Pola, ...] = (
    Pola(
        nama="aws-access-key",
        regex=r"\bAKIA[0-9A-Z]{16}\b",
        deskripsi="AWS Access Key ID",
    ),
    Pola(
        nama="aws-secret-key",
        # Kunci rahasia AWS: 40 karakter base64 di dekat kata aws_secret.
        regex=r"(?i)aws_secret[^=\n]{0,20}=\s*['\"]?([A-Za-z0-9/+=]{40})['\"]?",
        deskripsi="AWS Secret Access Key",
    ),
    Pola(
        nama="github-token",
        regex=r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b",
        deskripsi="Token GitHub (classic / OAuth / user-to-server)",
    ),
    Pola(
        nama="github-fine-grained-token",
        regex=r"\bgithub_pat_[A-Za-z0-9_]{22,}\b",
        deskripsi="Token GitHub fine-grained (github_pat_)",
    ),
    Pola(
        nama="gitlab-token",
        regex=r"\bglpat-[A-Za-z0-9_\-]{20}\b",
        deskripsi="Token GitLab (glpat-)",
    ),
    Pola(
        nama="slack-token",
        regex=r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b",
        deskripsi="Token Slack (xoxb / xoxp / xoxa / xoxr / xoxs)",
    ),
    Pola(
        nama="private-key",
        regex=r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
        deskripsi="Kunci privat (PEM)",
    ),
    Pola(
        nama="google-api-key",
        regex=r"\bAIza[0-9A-Za-z_\-]{35}\b",
        deskripsi="Kunci API Google (AIza...)",
    ),
    Pola(
        nama="stripe-key",
        regex=r"\b[rs]k_(?:live|test)_[A-Za-z0-9]{16,}\b",
        deskripsi="Kunci Stripe (sk_live / sk_test / rk_...)",
    ),
    Pola(
        nama="telegram-bot-token",
        regex=r"\b[0-9]{5,16}:[A-Za-z0-9_\-]{35}\b",
        deskripsi="Token bot Telegram",
    ),
    Pola(
        nama="jwt",
        regex=r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b",
        deskripsi="JSON Web Token (JWT)",
    ),
    Pola(
        nama="database-url-password",
        regex=r"(?i)(?:postgres|postgresql|mysql|mongodb(?:\+srv)?|redis)://[^:\s/]+:([^@\s/]{1,64})@",
        deskripsi="URL basis data yang mengandung password",
    ),
    Pola(
        nama="password-assignment",
        # password = "nilai" / PASSWORD: 'nilai' — nilai minimal 8 karakter.
        regex=r"(?i)(?:password|passwd|pwd)\s*[:=]\s*['\"][^'\"]{8,}['\"]",
        deskripsi="Penugasan password dengan nilai",
    ),
    Pola(
        nama="api-key-assignment",
        regex=r"(?i)(?:api[_-]?key|apikey|client[_-]?secret)\s*[:=]\s*['\"][^'\"]{16,}['\"]",
        deskripsi="Penugasan API key / client secret dengan nilai panjang",
    ),
    Pola(
        nama="bearer-token",
        regex=r"(?i)authorization\s*[:=]\s*['\"]?Bearer\s+[A-Za-z0-9_\-\.=]{20,}['\"]?",
        deskripsi="Header Authorization Bearer dengan token panjang",
    ),
)


def daftar_pola() -> list[Pola]:
    """Kembalikan salinan daftar pola rahasia."""
    return list(POLA_RAHASIA)

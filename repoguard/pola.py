"""Kumpulan pola rahasia yang dipindai RepoGuard.

Setiap pola punya nama, ekspresi reguler, deskripsi Bahasa Indonesia,
dan tingkat keparahan ("tinggi" atau "sedang"). Pola ditulis konservatif:
lebih baik melewatkan satu rahasia eksotis daripada berteriak pada setiap
string panjang yang tidak bersalah — itu urusan detektor entropi di
``pemindai.py``.
"""

from __future__ import annotations

import json
import os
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


TINGKAT_VALID = ("tinggi", "sedang")


class KesalahanPolaKustom(ValueError):
    """Berkas pola kustom bermasalah; pesannya ramah untuk pengguna."""


def muat_pola_kustom(jalur: str) -> list[Pola]:
    """Muat pola kustom dari berkas JSON.

    Format berkas::

        {"pola": [{"nama": "...", "regex": "...",
                   "deskripsi": "...", "tingkat": "tinggi"}]}

    ``deskripsi`` boleh dikosongkan (dipakai nama pola), ``tingkat``
    bawaan "tinggi" dan harus "tinggi" atau "sedang". Nama pola tidak
    boleh kosong, duplikat, atau sama dengan pola bawaan; regex harus
    bisa dikompilasi. Kalau ada yang tidak beres, lempar
    :class:`KesalahanPolaKustom` dengan pesan Bahasa Indonesia yang jelas.
    """
    if not os.path.isfile(jalur):
        raise KesalahanPolaKustom(
            f"Berkas pola tidak ditemukan: {jalur} — periksa lagi "
            "penulisan jalurnya ya."
        )
    try:
        with open(jalur, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError:
        raise KesalahanPolaKustom(
            f"Berkas pola bukan JSON yang valid: {jalur} — periksa lagi "
            "kurung kurawal, koma, dan tanda kutipnya."
        )
    except OSError:
        raise KesalahanPolaKustom(
            f"Berkas pola tidak bisa dibaca: {jalur} — periksa izin bacanya."
        )
    if not isinstance(data, dict) or not isinstance(data.get("pola"), list):
        raise KesalahanPolaKustom(
            f"Berkas pola harus berisi objek JSON dengan kunci \"pola\" "
            f"yang berisi daftar pola: {jalur}."
        )
    nama_bawaan = {pola.nama for pola in POLA_RAHASIA}
    pola_kustom: list[Pola] = []
    nama_terlihat: set[str] = set()
    for nomor, entri in enumerate(data["pola"], start=1):
        if not isinstance(entri, dict):
            raise KesalahanPolaKustom(
                f"Pola ke-{nomor} di {jalur} harus berupa objek, bukan "
                f"{type(entri).__name__}."
            )
        nama = entri.get("nama")
        if not isinstance(nama, str) or not nama.strip():
            raise KesalahanPolaKustom(
                f"Pola ke-{nomor} di {jalur} tidak punya nama yang valid "
                "— isi \"nama\" dengan teks, mis. \"token-internal\"."
            )
        if nama in nama_bawaan:
            raise KesalahanPolaKustom(
                f'Nama pola "{nama}" di {jalur} sudah dipakai pola bawaan '
                "— pilih nama lain."
            )
        if nama in nama_terlihat:
            raise KesalahanPolaKustom(
                f'Nama pola "{nama}" muncul dua kali di {jalur} — '
                "setiap nama pola harus unik."
            )
        regex = entri.get("regex")
        if not isinstance(regex, str) or not regex:
            raise KesalahanPolaKustom(
                f'Pola "{nama}" di {jalur} tidak punya regex yang valid '
                "— isi \"regex\" dengan ekspresi reguler."
            )
        try:
            re.compile(regex)
        except re.error as galat:
            raise KesalahanPolaKustom(
                f'Regex pola "{nama}" di {jalur} tidak bisa dikompilasi: '
                f"{galat} — perbaiki penulisannya ya."
            )
        tingkat = entri.get("tingkat", "tinggi")
        if tingkat not in TINGKAT_VALID:
            raise KesalahanPolaKustom(
                f'Tingkat pola "{nama}" di {jalur} harus "tinggi" atau '
                f'"sedang", bukan {tingkat!r}.'
            )
        deskripsi = entri.get("deskripsi") or nama
        if not isinstance(deskripsi, str):
            raise KesalahanPolaKustom(
                f'Deskripsi pola "{nama}" di {jalur} harus berupa teks.'
            )
        pola_kustom.append(
            Pola(nama=nama, regex=regex, deskripsi=deskripsi, tingkat=tingkat)
        )
        nama_terlihat.add(nama)
    return pola_kustom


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

"""Mesin pemindai RepoGuard: cari pola rahasia di teks dan berkas.

Pemindaian berjalan per baris supaya nomor baris temuan selalu tepat.
Selain pola bernama dari ``pola.py``, ada detektor entropi: string yang
dikutip, panjangnya minimal 20 karakter, dan entropi Shannon-nya tinggi
(>= 4,5 bit per karakter) dicurigai sebagai token acak — misalnya kunci
yang formatnya tidak dikenal. Potongan rahasia yang ditampilkan selalu
disensor sebagian supaya laporan aman dibagikan.

Berkas lockfile (package-lock.json, yarn.lock, dan sejenisnya) dilewati
saat memindai direktori: berkas itu digenerate otomatis dan penuh hash
publik paket, bukan rahasia. Baris field ``"integrity": "sha512-..."``
juga dilewati di berkas apa pun — hash itu hash publik paket npm, bukan
token. Berkas lockfile yang disebut eksplisit sebagai jalur tetap
dipindai (niat pengguna jelas), tapi baris integrity-nya tetap dilewati.
"""

from __future__ import annotations

import math
import os
import re
import sys
from dataclasses import dataclass, field

from repoguard.abaikan import (
    NAMA_BERKAS_ABAIKAN,
    apakah_diabaikan,
    baca_pola_abaikan,
    saring_pola,
)
from repoguard.pola import POLA_RAHASIA

# String ber-entropi tinggi: dikutip, minimal 20 karakter.
_ENTROPI_MIN = 4.5
_PANJANG_ENTROPI_MIN = 20
_RE_STRING_DIKUTIP = re.compile(r"""['"]([A-Za-z0-9_\-+/=]{20,})['"]""")

# Baris field "integrity" di lockfile npm: hash publik paket, bukan rahasia.
_RE_INTEGRITY = re.compile(
    r"""^\s*"integrity"\s*:\s*"sha(?:256|384|512)-[A-Za-z0-9+/=]+",?\s*$"""
)

# Berkas lockfile yang dilewati saat memindai direktori (digenerate
# otomatis; isinya hash publik paket). Jalur eksplisit tetap dipindai.
BERKAS_LOCKFILE = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "pnpm-lock.yml",
        "bun.lockb",
        "composer.lock",
        "Pipfile.lock",
        "poetry.lock",
        "Gemfile.lock",
        "go.sum",
        "Cargo.lock",
    }
)

# Direktori yang tidak pernah dipindai saat menelusuri sebuah direktori.
DIREKTORI_DILEWATI = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".venv",
        "venv",
        "node_modules",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        "dist",
        "build",
        ".idea",
        ".vscode",
    }
)

# Berkas biner yang dilewati: kenali dari ekstensi umum.
EKSTENSI_BINER = frozenset(
    {
        ".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".zip",
        ".tar", ".gz", ".7z", ".rar", ".exe", ".dll", ".so", ".dylib",
        ".woff", ".woff2", ".ttf", ".otf", ".mp3", ".mp4", ".mov",
        ".sqlite", ".db", ".pyc", ".class", ".o", ".a",
    }
)


@dataclass
class Temuan:
    """Satu rahasia yang ditemukan."""

    berkas: str
    baris: int
    kolom: int
    pola: str
    deskripsi: str
    tingkat: str
    potongan: str

    def sensor(self) -> str:
        """Potongan dengan bagian tengah disensor (tampilkan 4 + 4 karakter)."""
        teks = self.potongan
        if len(teks) <= 10:
            return "*" * len(teks)
        return teks[:4] + "*" * (len(teks) - 8) + teks[-4:]

    def ke_dict(self) -> dict:
        """Representasi JSON temuan; potongan selalu tersensor."""
        return {
            "berkas": self.berkas,
            "baris": self.baris,
            "kolom": self.kolom,
            "pola": self.pola,
            "deskripsi": self.deskripsi,
            "tingkat": self.tingkat,
            "potongan": self.sensor(),
        }


def entropi_shannon(teks: str) -> float:
    """Hitung entropi Shannon (bit per karakter) dari sebuah string."""
    if not teks:
        return 0.0
    frekuensi: dict[str, int] = {}
    for huruf in teks:
        frekuensi[huruf] = frekuensi.get(huruf, 0) + 1
    total = len(teks)
    return -sum(
        (jumlah / total) * math.log2(jumlah / total)
        for jumlah in frekuensi.values()
    )


def pindai_teks(teks: str, nama_berkas: str = "<teks>") -> list[Temuan]:
    """Pindai satu teks, kembalikan daftar temuan (urut nomor baris)."""
    pola_terkompilasi = [
        (pola, pola.kompilasi()) for pola in POLA_RAHASIA
    ]
    temuan: list[Temuan] = []
    for nomor, baris in enumerate(teks.splitlines(), start=1):
        if _RE_INTEGRITY.match(baris):
            # Hash integrity lockfile npm: hash publik paket, bukan rahasia.
            continue
        for pola, regex in pola_terkompilasi:
            for cocok in regex.finditer(baris):
                # Untuk pola dengan grup tangkap (mis. database-url),
                # laporkan grupnya, bukan seluruh kecocokan.
                potongan = cocok.group(1) if cocok.groups() else cocok.group(0)
                kolom = baris.find(potongan, cocok.start()) + 1
                temuan.append(
                    Temuan(
                        berkas=nama_berkas,
                        baris=nomor,
                        kolom=kolom,
                        pola=pola.nama,
                        deskripsi=pola.deskripsi,
                        tingkat=pola.tingkat,
                        potongan=potongan,
                    )
                )
        # Detektor entropi: string dikutip yang terlihat acak.
        for cocok in _RE_STRING_DIKUTIP.finditer(baris):
            kandidat = cocok.group(1)
            if entropi_shannon(kandidat) < _ENTROPI_MIN:
                continue
            # Jangan laporkan dua kali kalau pola bernama sudah menangkapnya.
            if any(
                t.baris == nomor
                and t.kolom <= cocok.start(1) + 1 <= t.kolom + len(t.potongan)
                for t in temuan
            ):
                continue
            temuan.append(
                Temuan(
                    berkas=nama_berkas,
                    baris=nomor,
                    kolom=cocok.start(1) + 1,
                    pola="high-entropy-string",
                    deskripsi="String ber-entropi tinggi (kemungkinan token acak)",
                    tingkat="sedang",
                    potongan=kandidat,
                )
            )
    temuan.sort(key=lambda t: (t.baris, t.kolom))
    return temuan


def _berkas_bisa_dibaca(jalur: str) -> bool:
    """Tebak apakah berkas ini teks (bukan biner) dari ekstensi + isinya."""
    if os.path.splitext(jalur)[1].lower() in EKSTENSI_BINER:
        return False
    try:
        with open(jalur, "rb") as fh:
            potongan = fh.read(8192)
    except OSError:
        return False
    return b"\x00" not in potongan


def pindai_berkas(jalur: str) -> list[Temuan]:
    """Pindai satu berkas; berkas biner atau tak terbaca dilewati."""
    if not _berkas_bisa_dibaca(jalur):
        return []
    try:
        with open(jalur, "r", encoding="utf-8", errors="strict") as fh:
            isi = fh.read()
    except (OSError, UnicodeDecodeError):
        return []
    return pindai_teks(isi, nama_berkas=jalur)


def _root_abaikan(jalur: str) -> str:
    """Root tempat .repoguardignore dibaca.

    Untuk direktori: direktori itu sendiri. Untuk satu berkas: telusuri ke
    atas dari direktori berkas sampai ketemu .repoguardignore (seperti
    .gitignore yang dicari ke atas); kalau tidak ada, direktori berkas.
    """
    if os.path.isdir(jalur):
        return jalur
    direktori = os.path.dirname(os.path.abspath(jalur))
    while True:
        if os.path.isfile(os.path.join(direktori, NAMA_BERKAS_ABAIKAN)):
            return direktori
        induk = os.path.dirname(direktori)
        if induk == direktori:
            return os.path.dirname(os.path.abspath(jalur))
        direktori = induk


def pindai_jalur(
    jalur: str, pola_tambahan: list[str] | None = None
) -> list[Temuan]:
    """Pindai satu berkas atau seluruh isi direktori (rekursif).

    Direktori yang dilewati: .git, node_modules, __pycache__, dan kawan-kawan
    (lihat DIREKTORI_DILEWATI). Berkas lockfile (package-lock.json dan
    sejenisnya, lihat BERKAS_LOCKFILE) juga dilewati saat menelusuri
    direktori — kecuali disebut eksplisit sebagai jalur. Berkas dan
    direktori yang cocok dengan ``.repoguardignore`` di root pindai atau
    dengan ``pola_tambahan`` (dari flag ``--abaikan``) juga dilewati.
    Pola yang tidak valid di ``.repoguardignore`` dilewati dengan
    peringatan ke stderr. Hasil diurutkan per berkas lalu per baris.
    """
    root = _root_abaikan(jalur)
    pola_mentah = baca_pola_abaikan(root) + list(pola_tambahan or [])
    pola_abaikan, peringatan = saring_pola(pola_mentah)
    for pesan in peringatan:
        print(f"RepoGuard: {pesan}", file=sys.stderr)

    def diabaikan(rel: str, apakah_dir: bool = False) -> bool:
        return apakah_diabaikan(rel, pola_abaikan, apakah_dir)

    temuan: list[Temuan] = []
    if os.path.isfile(jalur):
        rel = os.path.relpath(jalur, root)
        if diabaikan(rel):
            return []
        return pindai_berkas(jalur)
    for akar, direktori, berkas in os.walk(jalur):
        direktori[:] = sorted(
            d
            for d in direktori
            if d not in DIREKTORI_DILEWATI
            and not diabaikan(os.path.relpath(os.path.join(akar, d), root), True)
        )
        for nama in sorted(berkas):
            if nama in BERKAS_LOCKFILE:
                continue
            jalur_berkas = os.path.join(akar, nama)
            if diabaikan(os.path.relpath(jalur_berkas, root)):
                continue
            temuan.extend(pindai_berkas(jalur_berkas))
    return temuan

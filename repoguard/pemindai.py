"""Mesin pemindai RepoGuard: cari pola rahasia di teks dan berkas.

Pemindaian berjalan per baris supaya nomor baris temuan selalu tepat.
Selain pola bernama dari ``pola.py``, ada detektor entropi: string yang
dikutip, panjangnya minimal 20 karakter, dan entropi Shannon-nya tinggi
(>= 4,5 bit per karakter) dicurigai sebagai token acak — misalnya kunci
yang formatnya tidak dikenal. Potongan rahasia yang ditampilkan selalu
disensor sebagian supaya laporan aman dibagikan.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

from repoguard.pola import POLA_RAHASIA

# String ber-entropi tinggi: dikutip, minimal 20 karakter.
_ENTROPI_MIN = 4.5
_PANJANG_ENTROPI_MIN = 20
_RE_STRING_DIKUTIP = re.compile(r"""['"]([A-Za-z0-9_\-+/=]{20,})['"]""")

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


def pindai_jalur(jalur: str) -> list[Temuan]:
    """Pindai satu berkas atau seluruh isi direktori (rekursif).

    Direktori yang dilewati: .git, node_modules, __pycache__, dan kawan-kawan
    (lihat DIREKTORI_DILEWATI). Hasil diurutkan per berkas lalu per baris.
    """
    temuan: list[Temuan] = []
    if os.path.isfile(jalur):
        return pindai_berkas(jalur)
    for akar, direktori, berkas in os.walk(jalur):
        direktori[:] = sorted(d for d in direktori if d not in DIREKTORI_DILEWATI)
        for nama in sorted(berkas):
            temuan.extend(pindai_berkas(os.path.join(akar, nama)))
    return temuan

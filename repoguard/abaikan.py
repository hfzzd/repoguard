"""Daftar abaikan RepoGuard: berkas .repoguardignore + pola --abaikan.

Berkas ``.repoguardignore`` diletakkan di root jalur yang dipindai, satu
pola glob per baris; baris kosong dan baris yang diawali ``#`` diabaikan.
Pola dicocokkan terhadap path relatif dari root pindai (``fnmatch``):

- pola tanpa ``/`` (mis. ``*.log``) cocok dengan nama berkas atau
  direktori di kedalaman mana pun;
- pola dengan ``/`` (mis. ``data/*.csv``) cocok dengan path relatifnya;
- pola yang diakhiri ``/`` (mis. ``vendor/``) cocok dengan direktori itu
  beserta seluruh isinya.

Pola yang tidak valid (mis. rentang karakter ``[a-`` yang tak tertutup)
tidak menggagalkan pemindaian: pola itu dilewati dan pengguna diberi
tahu dengan pesan yang ramah.
"""

from __future__ import annotations

import fnmatch
import os
import re

NAMA_BERKAS_ABAIKAN = ".repoguardignore"


def baca_pola_abaikan(root: str) -> list[str]:
    """Baca pola dari .repoguardignore di root; [] kalau berkas tak ada."""
    jalur = os.path.join(root, NAMA_BERKAS_ABAIKAN)
    try:
        with open(jalur, "r", encoding="utf-8") as fh:
            baris = fh.read().splitlines()
    except OSError:
        return []
    pola: list[str] = []
    for baris_mentah in baris:
        baris_bersih = baris_mentah.strip()
        if not baris_bersih or baris_bersih.startswith("#"):
            continue
        pola.append(baris_bersih)
    return pola


def _kurung_tak_tertutup(pola: str) -> bool:
    """True kalau ada `[` yang tak punya `]` penutup (kesalahan ketik umum).

    ``fnmatch`` sendiri memaafkan kurung tak tertutup (dianggap literal),
    jadi pola seperti ``[a-`` akan diam-diam tak pernah cocok — lebih baik
    diberitahu ke pengguna daripada diam-diam tak berfungsi.
    """
    i = 0
    while True:
        i = pola.find("[", i)
        if i == -1:
            return False
        j = i + 1
        if j < len(pola) and pola[j] == "!":
            j += 1
        if j < len(pola) and pola[j] == "]":
            j += 1
        if pola.find("]", j) == -1:
            return True
        i = pola.find("]", j) + 1


def validasi_pola(pola: str) -> str | None:
    """Kembalikan pesan kesalahan kalau pola glob tidak valid, None kalau ok."""
    if _kurung_tak_tertutup(pola):
        return (
            f"Pola abaikan tidak valid: {pola!r} "
            "(kelas karakter '[' tidak tertutup ']')"
        )
    try:
        fnmatch.translate(pola)
    except re.error as exc:
        return f"Pola abaikan tidak valid: {pola!r} ({exc})"
    return None


def pola_cocok(pola: str, rel: str, apakah_dir: bool = False) -> bool:
    """Cocokkan satu pola glob terhadap path relatif dari root pindai."""
    rel = rel.replace(os.sep, "/")
    if pola.endswith("/"):
        direktori = pola.rstrip("/")
        return rel == direktori or rel.startswith(direktori + "/")
    if "/" not in pola:
        # Cocok dengan nama berkas/direktori di kedalaman mana pun.
        return any(fnmatch.fnmatch(bagian, pola) for bagian in rel.split("/"))
    if apakah_dir:
        return fnmatch.fnmatch(rel, pola) or fnmatch.fnmatch(rel, pola.rstrip("/"))
    return fnmatch.fnmatch(rel, pola)


def apakah_diabaikan(rel: str, pola_abaikan: list[str], apakah_dir: bool = False) -> bool:
    """True kalau path relatif cocok dengan salah satu pola abaikan."""
    return any(pola_cocok(pola, rel, apakah_dir) for pola in pola_abaikan)


def saring_pola(pola_mentah: list[str]) -> tuple[list[str], list[str]]:
    """Pisahkan pola valid dari yang tidak valid.

    Kembalikan (pola_valid, pesan_peringatan). Pola tidak valid dilewati
    saja — pemindaian tetap jalan dengan pola yang tersisa.
    """
    valid: list[str] = []
    peringatan: list[str] = []
    for pola in pola_mentah:
        kesalahan = validasi_pola(pola)
        if kesalahan is None:
            valid.append(pola)
        else:
            peringatan.append(
                f"{kesalahan} — pola ini dilewati, perbaiki penulisannya ya."
            )
    return valid, peringatan

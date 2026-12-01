"""Antarmuka baris perintah RepoGuard.

Perintah:
    repoguard pindai [JALUR] [--abaikan POLA ...] [--json] [--pola BERKAS ...]
                                   [--staged]
                                   Pindai berkas atau direktori (bawaan: .)
    repoguard pola                 Tampilkan semua pola rahasia yang dipindai
    repoguard pasang-hook [--timpa]
                                   Pasang git pre-commit hook
    repoguard --version            Tampilkan versi

Pola kustom (--pola) dibaca dari berkas JSON berisi
{"pola": [{"nama": ..., "regex": ..., "deskripsi": ..., "tingkat": ...}]}
dan dipindai bersama 15 pola bawaan + detektor entropi. Berkas pola
yang rusak (tidak ada, JSON tidak valid, regex salah, nama/tingkat
tidak valid) ditolak dengan pesan ramah dan kode keluar 2.

Mode --staged memindai hanya perubahan yang sudah `git add` (bukan
seluruh repo); nomor baris temuan adalah nomor baris di berkas baru.
Di luar repo git, atau kalau git tidak ada, keluar dengan kode 2.

Mode --json mencetak satu objek JSON ke stdout (cocok untuk CI dan
perkakas lain): {"bersih": bool, "jumlah": n, "temuan": [...],
"ringkasan": {"tinggi": n, "sedang": n}}. Potongan rahasia di JSON
tetap tersensor, sama seperti keluaran teks.

Kode keluar: 0 kalau bersih, 1 kalau ada rahasia ditemukan, 2 kalau
penggunaan salah (mis. jalur tidak ada). Kode 1 inilah yang membuat
RepoGuard cocok dipasang sebagai git hook pre-commit: commit batal
otomatis saat ada rahasia.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from repoguard import __version__
from repoguard.abaikan import validasi_pola
from repoguard.hook import pasang_hook
from repoguard.pemindai import Temuan, pindai_jalur, pindai_staged
from repoguard.pola import POLA_RAHASIA, KesalahanPolaKustom, muat_pola_kustom


def _tampilkan_temuan(temuan: list[Temuan]) -> None:
    """Cetak temuan dengan potongan tersensor, dikelompokkan per berkas."""
    berkas_terakhir = ""
    for t in temuan:
        if t.berkas != berkas_terakhir:
            print(f"\n{t.berkas}")
            berkas_terakhir = t.berkas
        print(
            f"  baris {t.baris}, kolom {t.kolom}: "
            f"[{t.tingkat}] {t.deskripsi} ({t.pola})"
        )
        print(f"    -> {t.sensor()}")


def _cetak_hasil(temuan: list[Temuan], sebagai_json: bool) -> int:
    """Cetak temuan (teks atau JSON) dan kembalikan kode keluar 0/1."""
    if sebagai_json:
        tinggi = sum(1 for t in temuan if t.tingkat == "tinggi")
        laporan = {
            "bersih": not temuan,
            "jumlah": len(temuan),
            "temuan": [t.ke_dict() for t in temuan],
            "ringkasan": {"tinggi": tinggi, "sedang": len(temuan) - tinggi},
        }
        print(json.dumps(laporan, indent=2, ensure_ascii=False))
        return 0 if not temuan else 1
    if not temuan:
        print("Bersih — tidak ada rahasia yang ditemukan. Aman untuk commit.")
        return 0
    print(
        f"PERINGATAN: {len(temuan)} kemungkinan rahasia ditemukan "
        f"di {len({t.berkas for t in temuan})} berkas."
    )
    _tampilkan_temuan(temuan)
    tinggi = sum(1 for t in temuan if t.tingkat == "tinggi")
    print(
        f"\nRingkasan: {len(temuan)} temuan "
        f"({tinggi} tingkat tinggi, {len(temuan) - tinggi} tingkat sedang)."
    )
    print(
        "Hapus atau pindahkan rahasia itu ke variabel lingkungan / "
        "secret manager sebelum commit."
    )
    return 1


def _perintah_pindai(
    jalur: str,
    pola_tambahan: list[str] | None = None,
    sebagai_json: bool = False,
    berkas_pola: list[str] | None = None,
    staged: bool = False,
) -> int:
    pola_kustom = []
    for berkas in berkas_pola or []:
        try:
            pola_kustom.extend(muat_pola_kustom(berkas))
        except KesalahanPolaKustom as galat:
            print(str(galat), file=sys.stderr)
            return 2
    if staged:
        temuan, kesalahan = pindai_staged(pola_kustom=pola_kustom)
        if kesalahan is not None:
            print(kesalahan, file=sys.stderr)
            return 2
        return _cetak_hasil(temuan, sebagai_json)
    if not os.path.exists(jalur):
        print(f"Jalur tidak ditemukan: {jalur}", file=sys.stderr)
        return 2
    for pola in pola_tambahan or []:
        kesalahan = validasi_pola(pola)
        if kesalahan is not None:
            print(
                f"{kesalahan} — perbaiki penulisannya ya, lalu coba lagi.",
                file=sys.stderr,
            )
            return 2
    temuan = pindai_jalur(
        jalur, pola_tambahan=pola_tambahan, pola_kustom=pola_kustom
    )
    return _cetak_hasil(temuan, sebagai_json)


def _perintah_pola() -> int:
    print(f"RepoGuard memindai {len(POLA_RAHASIA)} pola bernama + detektor entropi:\n")
    for pola in POLA_RAHASIA:
        print(f"  {pola.nama:<28} [{pola.tingkat}] {pola.deskripsi}")
    print(
        "\n  high-entropy-string         [sedang] "
        "String ber-entropi tinggi (kemungkinan token acak)"
    )
    return 0


def _perintah_pasang_hook(timpa: bool) -> int:
    kode, pesan = pasang_hook(timpa=timpa)
    print(pesan, file=sys.stderr if kode else sys.stdout)
    return kode


def _buat_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repoguard",
        description=(
            "Pemindai rahasia pre-commit — cegah API key, token, dan "
            "password bocor ke Git."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="perintah")
    pindai = sub.add_parser(
        "pindai", help="Pindai berkas atau direktori (bawaan: direktori kerja)"
    )
    pindai.add_argument("jalur", nargs="?", default=".", help="Berkas/direktori")
    pindai.add_argument(
        "--abaikan",
        action="append",
        default=[],
        metavar="POLA",
        help=(
            "Pola glob yang dilewati saat memindai "
            "(boleh dipakai berulang; lihat .repoguardignore)"
        ),
    )
    pindai.add_argument(
        "--json",
        action="store_true",
        help=(
            "Cetak hasil sebagai satu objek JSON "
            "(untuk CI dan perkakas lain; kode keluar tetap 0/1/2)"
        ),
    )
    pindai.add_argument(
        "--pola",
        action="append",
        default=[],
        metavar="BERKAS",
        help=(
            "Berkas JSON berisi pola kustom "
            '({"pola": [{"nama": ..., "regex": ..., "deskripsi": ..., '
            '"tingkat": "tinggi"|"sedang"}]}); boleh dipakai berulang'
        ),
    )
    pindai.add_argument(
        "--staged",
        action="store_true",
        help=(
            "Pindai hanya perubahan yang sudah di-stage (git add), "
            "bukan seluruh repo"
        ),
    )
    sub.add_parser("pola", help="Tampilkan semua pola rahasia yang dipindai")
    hook = sub.add_parser(
        "pasang-hook", help="Pasang git pre-commit hook RepoGuard"
    )
    hook.add_argument(
        "--timpa",
        action="store_true",
        help="Timpa hook pre-commit yang sudah ada",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _buat_parser()
    args = parser.parse_args(argv)
    if args.perintah == "pindai":
        return _perintah_pindai(
            args.jalur, args.abaikan, args.json, args.pola, args.staged
        )
    if args.perintah == "pola":
        return _perintah_pola()
    if args.perintah == "pasang-hook":
        return _perintah_pasang_hook(args.timpa)
    parser.print_help()
    return 0

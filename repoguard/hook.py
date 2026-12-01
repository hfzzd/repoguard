"""Perintah pasang-hook: tulis git pre-commit hook yang menjalankan RepoGuard.

Hook yang ditulis adalah skrip shell kecil: pindah ke root repo, lalu
jalankan ``python3 -m repoguard pindai --staged`` — hanya perubahan
yang sudah di-stage (``git add``) yang dicek, jadi berkas yang belum
mau di-commit tidak ikut menghalangi. Kalau pemindaian menemukan
rahasia, RepoGuard keluar dengan kode 1 dan commit otomatis batal.
"""

from __future__ import annotations

import os
import stat

ISI_HOOK = """#!/bin/sh
# RepoGuard — batalkan commit kalau ada rahasia yang terdeteksi.
# Dibuat oleh `repoguard pasang-hook`. Hapus berkas ini untuk melepas hook.
cd "$(git rev-parse --show-toplevel)" || exit 1
exec python3 -m repoguard pindai --staged
"""



def cari_git_dir(mulai: str = ".") -> str | None:
    """Cari direktori .git dari `mulai` ke atas; None kalau bukan repo git."""
    direktori = os.path.abspath(mulai)
    while True:
        kandidat = os.path.join(direktori, ".git")
        if os.path.isdir(kandidat):
            return kandidat
        if os.path.isfile(kandidat):
            # Worktree / submodule: berkas .git berisi "gitdir: <jalur>".
            try:
                with open(kandidat, "r", encoding="utf-8") as fh:
                    isi = fh.read().strip()
            except OSError:
                return None
            if isi.startswith("gitdir:"):
                jalur_git = isi[len("gitdir:"):].strip()
                if not os.path.isabs(jalur_git):
                    jalur_git = os.path.join(direktori, jalur_git)
                if os.path.isdir(jalur_git):
                    return jalur_git
            return None
        induk = os.path.dirname(direktori)
        if induk == direktori:
            return None
        direktori = induk


def pasang_hook(mulai: str = ".", timpa: bool = False) -> tuple[int, str]:
    """Tulis .git/hooks/pre-commit. Kembalikan (kode_keluar, pesan)."""
    git_dir = cari_git_dir(mulai)
    if git_dir is None:
        return 1, (
            "Bukan repo git — pindah dulu ke dalam repo git, baru jalankan "
            "`repoguard pasang-hook`."
        )
    jalur_hook = os.path.join(git_dir, "hooks", "pre-commit")
    if os.path.exists(jalur_hook) and not timpa:
        return 1, (
            f"Hook pre-commit sudah ada di {jalur_hook} — tidak ditimpa "
            "supaya hook lamamu aman. Pakai `repoguard pasang-hook --timpa` "
            "kalau memang mau menggantinya dengan hook RepoGuard."
        )
    os.makedirs(os.path.dirname(jalur_hook), exist_ok=True)
    with open(jalur_hook, "w", encoding="utf-8") as fh:
        fh.write(ISI_HOOK)
    os.chmod(jalur_hook, os.stat(jalur_hook).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return 0, (
        f"Hook pre-commit RepoGuard terpasang di {jalur_hook}. Mulai sekarang "
        "commit akan batal otomatis kalau ada rahasia yang terdeteksi."
    )

"""Unit test pola rahasia RepoGuard.

Setiap pola bernama diuji dua arah: menemukan contoh aslinya, dan TIDAK
menemukan teks bersih. Semua nilai contoh adalah nilai contoh dokumentasi
(mis. contoh dari dokumentasi AWS / jwt.io), BUKAN rahasia asli.
"""

import unittest

from repoguard.pola import POLA_RAHASIA, daftar_pola


# Contoh untuk setiap pola bernama: (nama_pola, contoh_teks, potongan_yang_diharapkan)
CONTOH_POLa = (
    ("aws-access-key", "AKIAIOSFODNN7EXAMPLE", "AKIAIOSFODNN7EXAMPLE"),
    (
        "aws-secret-key",
        'aws_secret_access_key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"',
        "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
    ),
    (
        "github-token",
        "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    ),
    (
        "github-fine-grained-token",
        "github_pat_11ABCDEFG0aBcDeFgHiJkL_mNoPqRs",
        "github_pat_11ABCDEFG0aBcDeFgHiJkL_mNoPqRs",
    ),
    # Contoh GitLab disusun lewat gabungan string supaya literal token
    # contohnya tidak tertulis utuh di berkas — GitHub secret scanning
    # memblokir push yang berisi literal berbentuk token asli.
    ("gitlab-token", "glpat-" + "aB3_" * 5, "glpat-" + "aB3_" * 5),
    (
        "slack-token",
        "xoxb-1234567890-ABCDEFGHIJ",
        "xoxb-1234567890-ABCDEFGHIJ",
    ),
    (
        "private-key",
        "-----BEGIN RSA PRIVATE KEY-----",
        "-----BEGIN RSA PRIVATE KEY-----",
    ),
    (
        "google-api-key",
        "AIzaAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        "AIzaAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    ),
    (
        "stripe-key",
        "sk_live_51H7example123456",
        "sk_live_51H7example123456",
    ),
    (
        "telegram-bot-token",
        "123456789:AAE11111111111111111111111111111111",
        "123456789:AAE11111111111111111111111111111111",
    ),
    (
        "jwt",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJVadQssw5c",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJVadQssw5c",
    ),
    (
        "database-url-password",
        "postgres://pengguna:rahasia123@localhost:5432/dbku",
        "rahasia123",
    ),
    (
        "password-assignment",
        'password = "rahasia123"',
        'password = "rahasia123"',
    ),
    (
        "api-key-assignment",
        'api_key = "abcdefghijklmnop1234"',
        'api_key = "abcdefghijklmnop1234"',
    ),
    (
        "bearer-token",
        "Authorization: Bearer abcdefghijklmnopqrstuvwx",
        "Authorization: Bearer abcdefghijklmnopqrstuvwx",
    ),
)

TEKS_BERSIH = (
    'nama = "Budi Santoso"',
    'versi = "1.0.0"',
    "print('Halo, dunia!')",
    "# komentar biasa tanpa rahasia",
    'kota = "Jakarta"',
    "total = 42",
    'pesan = "selamat datang di aplikasi kami"',
    "AKIA123",  # terlalu pendek untuk kunci AWS
    "ghp_abc",  # terlalu pendek untuk token GitHub
    'password = ""',  # nilai kosong, bukan penugasan rahasia
    'api_key = "pendek"',  # nilai terlalu pendek
)


class TestPolaMenemukanContoh(unittest.TestCase):
    """Setiap pola bernama menemukan contoh aslinya."""

    def test_jumlah_pola(self):
        self.assertEqual(len(POLA_RAHASIA), 15)
        self.assertEqual(len(daftar_pola()), 15)

    def test_nama_pola_unik(self):
        nama = [pola.nama for pola in POLA_RAHASIA]
        self.assertEqual(len(nama), len(set(nama)))

    def test_semua_pola_punya_deskripsi_dan_tingkat(self):
        for pola in POLA_RAHASIA:
            self.assertTrue(pola.deskripsi)
            self.assertIn(pola.tingkat, ("tinggi", "sedang"))

    def test_setiap_pola_menemukan_contohnya(self):
        pola_per_nama = {pola.nama: pola for pola in POLA_RAHASIA}
        self.assertEqual(
            set(pola_per_nama),
            {nama for nama, _, _ in CONTOH_POLa},
            "daftar contoh test harus mencakup semua pola",
        )
        for nama, contoh, potongan in CONTOH_POLa:
            with self.subTest(pola=nama):
                cocok = pola_per_nama[nama].kompilasi().search(contoh)
                self.assertIsNotNone(cocok, f"pola {nama} tidak menemukan contohnya")
                ditemukan = (
                    cocok.group(1) if cocok.groups() else cocok.group(0)
                )
                self.assertEqual(ditemukan, potongan)


class TestPolaTidakMenemukanTeksBersih(unittest.TestCase):
    """Tidak ada pola bernama yang berteriak pada teks bersih."""

    def test_teks_bersih_tidak_cocok(self):
        pola_terkompilasi = [
            (pola.nama, pola.kompilasi()) for pola in POLA_RAHASIA
        ]
        for teks in TEKS_BERSIH:
            with self.subTest(teks=teks):
                for nama, regex in pola_terkompilasi:
                    self.assertIsNone(
                        regex.search(teks),
                        f"pola {nama} keliru menemukan {teks!r}",
                    )


if __name__ == "__main__":
    unittest.main()

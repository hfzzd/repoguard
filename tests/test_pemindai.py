"""Unit test mesin pemindai RepoGuard (pemindai.py)."""

import os
import tempfile
import unittest

from repoguard.pemindai import (
    BERKAS_LOCKFILE,
    DIREKTORI_DILEWATI,
    EKSTENSI_BINER,
    Temuan,
    entropi_shannon,
    pindai_berkas,
    pindai_jalur,
    pindai_teks,
)


class TestEntropiShannon(unittest.TestCase):
    def test_teks_kosong_nol(self):
        self.assertEqual(entropi_shannon(""), 0.0)

    def test_satu_huruf_berulang_nol(self):
        self.assertEqual(entropi_shannon("aaaaaaaaaaaaaaaaaaaaaaaa"), 0.0)

    def test_dua_huruf_sama_sering_satu_bit(self):
        self.assertAlmostEqual(entropi_shannon("abababab"), 1.0)

    def test_string_acak_lebih_tinggi_dari_teks_biasa(self):
        acak = "Xk9mQ2vL8zR4tY7wN3pS6dF1hJ5a"
        biasa = "selamat datang di aplikasi kami"
        self.assertGreater(entropi_shannon(acak), 4.5)
        self.assertLess(entropi_shannon(biasa), 4.5)


class TestSensorPotongan(unittest.TestCase):
    def test_potongan_panjang_tampilkan_empat_awal_dan_akhir(self):
        temuan = Temuan("f.py", 1, 1, "aws-access-key", "x", "tinggi",
                        "AKIAIOSFODNN7EXAMPLE")
        sensor = temuan.sensor()
        self.assertTrue(sensor.startswith("AKIA"))
        self.assertTrue(sensor.endswith("MPLE"))
        self.assertEqual(len(sensor), len("AKIAIOSFODNN7EXAMPLE"))
        self.assertNotIn("IOSFODNN7EXA", sensor)

    def test_potongan_pendek_disensor_seluruhnya(self):
        temuan = Temuan("f.py", 1, 1, "x", "x", "tinggi", "rahasia123")
        self.assertEqual(temuan.sensor(), "*" * 10)


class TestPindaiTeks(unittest.TestCase):
    def test_temuan_mencatat_berkas_baris_kolom_yang_benar(self):
        teks = 'nama = "Budi"\napi_key = "abcdefghijklmnop1234"\n'
        temuan = pindai_teks(teks, nama_berkas="config.py")
        self.assertEqual(len(temuan), 1)
        self.assertEqual(temuan[0].berkas, "config.py")
        self.assertEqual(temuan[0].baris, 2)
        self.assertEqual(temuan[0].pola, "api-key-assignment")
        self.assertEqual(temuan[0].tingkat, "tinggi")

    def test_teks_bersih_tanpa_temuan(self):
        teks = 'nama = "Budi Santoso"\nversi = "1.0.0"\nprint("halo")\n'
        self.assertEqual(pindai_teks(teks), [])

    def test_string_entropi_tinggi_diduga_token_acak(self):
        temuan = pindai_teks('token = "Xk9mQ2vL8zR4tY7wN3pS6dF1hJ5a"\n')
        self.assertEqual(len(temuan), 1)
        self.assertEqual(temuan[0].pola, "high-entropy-string")
        self.assertEqual(temuan[0].tingkat, "sedang")

    def test_string_entropi_rendah_tidak_diduga(self):
        temuan = pindai_teks('pesan = "aaaaaaaaaaaaaaaaaaaaaaaa"\n')
        self.assertEqual(temuan, [])

    def test_token_berpola_tidak_dilaporkan_ganda_oleh_entropi(self):
        # Token GitHub sudah tertangkap pola bernama; detektor entropi
        # tidak boleh menambah temuan kedua untuk string yang sama.
        temuan = pindai_teks(
            'kunci = "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"\n'
        )
        self.assertEqual(len(temuan), 1)
        self.assertEqual(temuan[0].pola, "github-token")

    def test_temuan_diurutkan_per_baris(self):
        teks = (
            'kunci = "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"\n'
            'aws = "AKIAIOSFODNN7EXAMPLE"\n'
        )
        temuan = pindai_teks(teks)
        self.assertEqual(
            [t.pola for t in temuan], ["github-token", "aws-access-key"]
        )


class TestPindaiBerkasDanJalur(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis(self, rel, isi, mode="w"):
        jalur = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(jalur), exist_ok=True)
        with open(jalur, mode, encoding="utf-8" if mode == "w" else None) as fh:
            fh.write(isi)
        return jalur

    def test_pindai_berkas_menemukan_rahasia(self):
        jalur = self._tulis("config.py", 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        temuan = pindai_berkas(jalur)
        self.assertEqual(len(temuan), 1)
        self.assertEqual(temuan[0].pola, "aws-access-key")

    def test_berkas_biner_dilewati(self):
        jalur = self._tulis("gambar.png", b"\x89PNG\r\n\x00AKIAIOSFODNN7EXAMPLE", "wb")
        self.assertEqual(pindai_berkas(jalur), [])
        self.assertIn(".png", EKSTENSI_BINER)

    def test_berkas_dengan_nul_dilewati(self):
        jalur = self._tulis("data.bin", b"teks\x00AKIAIOSFODNN7EXAMPLE", "wb")
        self.assertEqual(pindai_berkas(jalur), [])

    def test_pindai_direktori_rekursif(self):
        self._tulis("a.py", 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        self._tulis("sub/b.py", "bersih = True\n")
        self._tulis("sub/c.py", 'token = "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"\n')
        temuan = pindai_jalur(self.root)
        self.assertEqual(len(temuan), 2)
        self.assertEqual(
            {os.path.basename(t.berkas) for t in temuan}, {"a.py", "c.py"}
        )

    def test_direktori_yang_dilewati_tidak_dipindai(self):
        self.assertIn(".git", DIREKTORI_DILEWATI)
        self.assertIn("node_modules", DIREKTORI_DILEWATI)
        self.assertIn("__pycache__", DIREKTORI_DILEWATI)
        for direktori in (".git", "node_modules", "__pycache__"):
            self._tulis(
                os.path.join(direktori, "rahasia.py"),
                'aws = "AKIAIOSFODNN7EXAMPLE"\n',
            )
        self._tulis("bersih.py", "x = 1\n")
        self.assertEqual(pindai_jalur(self.root), [])

    def test_repoguardignore_dihormati_saat_pindai_direktori(self):
        self._tulis(".repoguardignore", "*.log\n")
        self._tulis("kunci.log", 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        self._tulis("config.py", 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        temuan = pindai_jalur(self.root)
        self.assertEqual(len(temuan), 1)
        self.assertTrue(temuan[0].berkas.endswith("config.py"))

    def test_berkas_yang_diabaikan_tidak_dipindai_walau_dipanggil_langsung(self):
        self._tulis(".repoguardignore", "kunci.log\n")
        jalur = self._tulis("kunci.log", 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        self.assertEqual(pindai_jalur(jalur), [])

    def test_pola_tambahan_dari_flag_abaikan(self):
        jalur = self._tulis("config.py", 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        self.assertEqual(pindai_jalur(jalur, pola_tambahan=["config.py"]), [])


class TestLockfileDanIntegrity(unittest.TestCase):
    """Temuan 30 Nov 2026: uji read-only ke MariRent menemukan 150
    false positive — 149 dari hash sha512 di field "integrity" pada
    package-lock.json + 1 string dummy plat nomor. Lockfile dan baris
    integrity harus dilewati supaya laporan di repo nyata bisa dipakai."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis(self, rel, isi, mode="w"):
        jalur = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(jalur), exist_ok=True)
        with open(jalur, mode, encoding="utf-8" if mode == "w" else None) as fh:
            fh.write(isi)
        return jalur

    def test_baris_integrity_sha512_tidak_dilaporkan(self):
        teks = (
            '    "integrity": "sha512-'
            "Xk9mQ2vL8zR4tY7wN3pS6dF1hJ5aB2cD3eF4gH6jK8lM9nP0qR1sT2uV3wX4yZ5"
            '",\n'
        )
        self.assertEqual(pindai_teks(teks), [])

    def test_baris_integrity_sha256_dan_sha384_juga_dilewati(self):
        teks = (
            '  "integrity": "sha256-abcDEF123+/==",\n'
            '  "integrity": "sha384-abcDEF123+/==",\n'
        )
        self.assertEqual(pindai_teks(teks), [])

    def test_baris_biasa_dengan_kata_integrity_tetap_dipindai(self):
        # Jangan sampai aturan ini menelan baris lain: string entropi
        # tinggi di luar field integrity tetap dilaporkan.
        temuan = pindai_teks('token = "Xk9mQ2vL8zR4tY7wN3pS6dF1hJ5a"\n')
        self.assertEqual(len(temuan), 1)

    def test_lockfile_dilewati_saat_pindai_direktori(self):
        for nama in ("package-lock.json", "yarn.lock", "composer.lock"):
            self.assertIn(nama, BERKAS_LOCKFILE)
            self._tulis(nama, 'aws = "AKIAIOSFODNN7EXAMPLE"\n')
        self._tulis("bersih.py", "x = 1\n")
        self.assertEqual(pindai_jalur(self.root), [])

    def test_lockfile_eksplisit_tetap_dipindai(self):
        # Jalur yang disebut langsung tetap dipindai — niat pengguna jelas.
        jalur = self._tulis(
            "package-lock.json", 'aws = "AKIAIOSFODNN7EXAMPLE"\n'
        )
        temuan = pindai_jalur(jalur)
        self.assertEqual(len(temuan), 1)
        self.assertEqual(temuan[0].pola, "aws-access-key")

    def test_lockfile_eksplisit_baris_integrity_tetap_dilewati(self):
        jalur = self._tulis(
            "package-lock.json",
            '    "integrity": "sha512-'
            "Xk9mQ2vL8zR4tY7wN3pS6dF1hJ5aB2cD3eF4gH6jK8lM9nP0qR1sT2uV3wX4yZ5"
            '",\n',
        )
        self.assertEqual(pindai_jalur(jalur), [])


if __name__ == "__main__":
    unittest.main()

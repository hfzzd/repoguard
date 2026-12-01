"""Unit test CLI RepoGuard (end-to-end lewat subprocess di /tmp)."""

import os
import subprocess
import sys
import tempfile
import unittest

# Root repo (induk direktori tests/) supaya `python3 -m repoguard` bisa
# diimpor tanpa instalasi.
ROOT_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONTOH_RAHASIA = 'aws_key = "AKIAIOSFODNN7EXAMPLE"\n'


def jalankan_cli(*args, cwd=None):
    """Jalankan `python3 -m repoguard ...` di direktori sementara."""
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT_REPO
    return subprocess.run(
        [sys.executable, "-m", "repoguard", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


class TestCliPindai(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis(self, nama, isi):
        jalur = os.path.join(self.root, nama)
        with open(jalur, "w", encoding="utf-8") as fh:
            fh.write(isi)
        return jalur

    def test_berkas_dengan_temuan_keluar_1(self):
        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", jalur)
        self.assertEqual(hasil.returncode, 1)
        self.assertIn("PERINGATAN", hasil.stdout)
        self.assertIn("aws-access-key", hasil.stdout)
        # Potongan rahasia tersensor di keluaran, bukan utuh.
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", hasil.stdout)

    def test_berkas_bersih_keluar_0(self):
        jalur = self._tulis("bersih.py", 'nama = "Budi Santoso"\n')
        hasil = jalankan_cli("pindai", jalur)
        self.assertEqual(hasil.returncode, 0)
        self.assertIn("Bersih", hasil.stdout)

    def test_direktori_bersih_keluar_0(self):
        self._tulis("a.py", 'nama = "Budi"\n')
        self._tulis("b.py", "total = 42\n")
        hasil = jalankan_cli("pindai", self.root)
        self.assertEqual(hasil.returncode, 0)

    def test_jalur_tak_ada_keluar_2(self):
        hasil = jalankan_cli("pindai", os.path.join(self.root, "tak-ada.py"))
        self.assertEqual(hasil.returncode, 2)
        self.assertIn("tidak ditemukan", hasil.stderr)

    def test_tanpa_jalur_memindai_direktori_kerja(self):
        self._tulis("rahasia.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", cwd=self.root)
        self.assertEqual(hasil.returncode, 1)

    def test_flag_abaikan_melewati_berkas(self):
        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", jalur, "--abaikan", "config.py")
        self.assertEqual(hasil.returncode, 0)


class TestCliJson(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis(self, nama, isi):
        jalur = os.path.join(self.root, nama)
        with open(jalur, "w", encoding="utf-8") as fh:
            fh.write(isi)
        return jalur

    def test_json_dengan_temuan_keluar_1_dan_bisa_diparse(self):
        import json

        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", jalur, "--json")
        self.assertEqual(hasil.returncode, 1)
        laporan = json.loads(hasil.stdout)
        self.assertFalse(laporan["bersih"])
        self.assertEqual(laporan["jumlah"], 1)
        self.assertEqual(laporan["ringkasan"], {"tinggi": 1, "sedang": 0})
        temuan = laporan["temuan"][0]
        self.assertEqual(temuan["pola"], "aws-access-key")
        self.assertEqual(temuan["baris"], 1)
        self.assertEqual(temuan["berkas"], jalur)
        # Potongan tersensor: rahasia utuh tidak boleh muncul di JSON.
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", hasil.stdout)
        self.assertIn("AKIA", temuan["potongan"])

    def test_json_bersih_keluar_0(self):
        import json

        self._tulis("bersih.py", 'nama = "Budi Santoso"\n')
        hasil = jalankan_cli("pindai", self.root, "--json")
        self.assertEqual(hasil.returncode, 0)
        laporan = json.loads(hasil.stdout)
        self.assertTrue(laporan["bersih"])
        self.assertEqual(laporan["jumlah"], 0)
        self.assertEqual(laporan["temuan"], [])
        self.assertEqual(laporan["ringkasan"], {"tinggi": 0, "sedang": 0})


class TestCliPolaDanVersi(unittest.TestCase):
    def test_pola_menampilkan_daftar(self):
        hasil = jalankan_cli("pola")
        self.assertEqual(hasil.returncode, 0)
        self.assertIn("15 pola bernama", hasil.stdout)
        for nama in (
            "aws-access-key",
            "github-token",
            "private-key",
            "jwt",
            "high-entropy-string",
        ):
            self.assertIn(nama, hasil.stdout)

    def test_version(self):
        hasil = jalankan_cli("--version")
        self.assertEqual(hasil.returncode, 0)
        self.assertIn("repoguard 0.1.0", hasil.stdout)

    def test_tanpa_perintah_menampilkan_bantuan(self):
        hasil = jalankan_cli()
        self.assertEqual(hasil.returncode, 0)
        self.assertIn("pindai", hasil.stdout)


if __name__ == "__main__":
    unittest.main()

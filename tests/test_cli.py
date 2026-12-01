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


class TestCliPolaKustom(unittest.TestCase):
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

    def _tulis_pola(self, data):
        import json

        return self._tulis("pola.json", json.dumps(data, ensure_ascii=False))

    def test_pola_kustom_menemukan_contohnya(self):
        berkas_pola = self._tulis_pola(
            {
                "pola": [
                    {
                        "nama": "token-internal",
                        "regex": "INTERNAL-[0-9]{6}",
                        "deskripsi": "Token internal perusahaan (contoh)",
                        "tingkat": "sedang",
                    }
                ]
            }
        )
        jalur = self._tulis("config.py", 'token = "INTERNAL-123456"\n')
        hasil = jalankan_cli("pindai", jalur, "--pola", berkas_pola)
        self.assertEqual(hasil.returncode, 1)
        self.assertIn("token-internal", hasil.stdout)

    def test_pola_bawaan_tetap_jalan_dengan_pola_kustom(self):
        berkas_pola = self._tulis_pola(
            {
                "pola": [
                    {
                        "nama": "token-internal",
                        "regex": "INTERNAL-[0-9]{6}",
                        "deskripsi": "Token internal (contoh)",
                    }
                ]
            }
        )
        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", jalur, "--pola", berkas_pola)
        self.assertEqual(hasil.returncode, 1)
        self.assertIn("aws-access-key", hasil.stdout)

    def test_berkas_pola_tidak_ada_keluar_2_ramah(self):
        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli(
            "pindai", jalur, "--pola", os.path.join(self.root, "tak-ada.json")
        )
        self.assertEqual(hasil.returncode, 2)
        self.assertIn("tidak ditemukan", hasil.stderr)

    def test_berkas_pola_rusak_keluar_2_ramah(self):
        berkas_pola = self._tulis("pola.json", "{bukan json")
        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", jalur, "--pola", berkas_pola)
        self.assertEqual(hasil.returncode, 2)
        self.assertIn("bukan JSON yang valid", hasil.stderr)

    def test_regex_pola_rusak_keluar_2_ramah(self):
        berkas_pola = self._tulis_pola(
            {"pola": [{"nama": "rusak", "regex": "([a-z", "deskripsi": "x"}]}
        )
        jalur = self._tulis("config.py", CONTOH_RAHASIA)
        hasil = jalankan_cli("pindai", jalur, "--pola", berkas_pola)
        self.assertEqual(hasil.returncode, 2)
        self.assertIn("tidak bisa dikompilasi", hasil.stderr)


class TestCliStaged(unittest.TestCase):
    """`pindai --staged` di repo git sementara di /tmp."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        subprocess.run(
            ["git", "init", "-q", self.root],
            check=True,
            capture_output=True,
            timeout=30,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis(self, nama, isi):
        jalur = os.path.join(self.root, nama)
        with open(jalur, "w", encoding="utf-8") as fh:
            fh.write(isi)
        return jalur

    def _git_add(self, *nama):
        subprocess.run(
            ["git", "add", *nama],
            cwd=self.root,
            check=True,
            capture_output=True,
            timeout=30,
        )

    def test_staged_dengan_rahasia_keluar_1_nomor_baris_benar(self):
        self._tulis(
            "config.py",
            'nama = "Budi"\nversi = "1.0.0"\n' + CONTOH_RAHASIA,
        )
        self._git_add("config.py")
        hasil = jalankan_cli("pindai", "--staged", cwd=self.root)
        self.assertEqual(hasil.returncode, 1)
        self.assertIn("aws-access-key", hasil.stdout)
        self.assertIn("baris 3", hasil.stdout)

    def test_belum_di_stage_tidak_ikut_dipindai(self):
        self._tulis("config.py", CONTOH_RAHASIA)
        # Sengaja TIDAK git add — rahasia belum mau di-commit.
        hasil = jalankan_cli("pindai", "--staged", cwd=self.root)
        self.assertEqual(hasil.returncode, 0)
        self.assertIn("Bersih", hasil.stdout)

    def test_staged_bersih_keluar_0(self):
        self._tulis("bersih.py", 'nama = "Budi Santoso"\n')
        self._git_add("bersih.py")
        hasil = jalankan_cli("pindai", "--staged", cwd=self.root)
        self.assertEqual(hasil.returncode, 0)

    def test_staged_dengan_pola_kustom(self):
        import json

        berkas_pola = self._tulis(
            "pola.json",
            json.dumps(
                {
                    "pola": [
                        {
                            "nama": "token-internal",
                            "regex": "INTERNAL-[0-9]{6}",
                            "deskripsi": "Token internal (contoh)",
                        }
                    ]
                }
            ),
        )
        self._tulis("config.py", 'token = "INTERNAL-123456"\n')
        self._git_add("config.py")
        hasil = jalankan_cli(
            "pindai", "--staged", "--pola", berkas_pola, cwd=self.root
        )
        self.assertEqual(hasil.returncode, 1)
        self.assertIn("token-internal", hasil.stdout)

    def test_di_luar_repo_git_keluar_2_ramah(self):
        tmp_luar = tempfile.TemporaryDirectory()
        try:
            hasil = jalankan_cli("pindai", "--staged", cwd=tmp_luar.name)
        finally:
            tmp_luar.cleanup()
        self.assertEqual(hasil.returncode, 2)
        self.assertIn("Bukan repo git", hasil.stderr)


class TestHookMemakaiStaged(unittest.TestCase):
    def test_isi_hook_memakai_pindai_staged(self):
        from repoguard.hook import ISI_HOOK

        self.assertIn("pindai --staged", ISI_HOOK)

    def test_pasang_hook_menulis_hook_staged(self):
        from repoguard.hook import pasang_hook

        tmp = tempfile.TemporaryDirectory()
        try:
            subprocess.run(
                ["git", "init", "-q", tmp.name],
                check=True,
                capture_output=True,
                timeout=30,
            )
            kode, _pesan = pasang_hook(mulai=tmp.name)
            self.assertEqual(kode, 0)
            with open(
                os.path.join(tmp.name, ".git", "hooks", "pre-commit"),
                encoding="utf-8",
            ) as fh:
                self.assertIn("pindai --staged", fh.read())
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()

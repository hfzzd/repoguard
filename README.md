# RepoGuard

Pemindai rahasia pre-commit untuk developer Indonesia — cegah API key,
token, dan password bocor ke Git sebelum terlambat.

Sekali rahasia ter-commit ke GitHub, ia tidak lagi rahasia: riwayat Git
menyimpannya selamanya, bot pemindai menemukannya dalam hitungan menit,
dan menggantinya berarti memutar semua kredensial yang bocor. RepoGuard
memindai berkasmu sebelum commit dan berteriak kalau ada yang mencurigakan.

Ditulis dalam Python murni tanpa dependensi eksternal (stdlib-only), jadi
bisa jalan di mana saja ada Python 3.9+.

## Instalasi

```bash
$ git clone https://github.com/hfzzd/repoguard
$ cd repoguard
$ pip install -e .
```

Tanpa instalasi pun bisa, langsung dari dalam repo:

```bash
$ python3 -m repoguard --version
repoguard 0.2.0
```

## Perintah

| Perintah | Fungsi | Kode keluar |
| --- | --- | --- |
| `repoguard pindai [JALUR]` | Pindai satu berkas atau direktori (bawaan: direktori kerja `.`) | 0 bersih, 1 ada temuan, 2 jalur tak ada / pola abaikan tak valid |
| `repoguard pindai --abaikan POLA` | Tambah pola glob yang dilewati (boleh berulang) | sama seperti `pindai` |
| `repoguard pindai --json` | Cetak hasil sebagai satu objek JSON (kode keluar tetap 0/1/2) | sama seperti `pindai` |
| `repoguard pindai --pola BERKAS` | Tambah pola rahasia kustom dari berkas JSON (boleh berulang) | sama seperti `pindai`, 2 bila berkas pola tak valid |
| `repoguard pindai --staged` | Pindai hanya perubahan yang sudah di-stage (`git add`), bukan seluruh repo | 0 bersih, 1 ada temuan, 2 bukan repo git |
| `repoguard pola` | Tampilkan semua pola rahasia yang dipindai | 0 |
| `repoguard pasang-hook [--timpa]` | Pasang git pre-commit hook di repo saat ini | 0 terpasang, 1 bukan repo git / hook sudah ada |
| `repoguard --version` | Tampilkan versi | 0 |

## Contoh

Pindai direktori kerja saat ini (berkas contoh di bawah berisi nilai
contoh dokumentasi, BUKAN rahasia asli):

```bash
$ cat config.py
# Contoh konfigurasi (nilai contoh dokumentasi, BUKAN rahasia asli)
aws_access_key_id = "AKIAIOSFODNN7EXAMPLE"
github_token = "ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
password = "rahasia123"

$ python3 -m repoguard pindai
PERINGATAN: 3 kemungkinan rahasia ditemukan di 1 berkas.

./config.py
  baris 2, kolom 22: [tinggi] AWS Access Key ID (aws-access-key)
    -> AKIA************MPLE
  baris 3, kolom 17: [tinggi] Token GitHub (classic / OAuth / user-to-server) (github-token)
    -> ghp_********************************AAAA
  baris 4, kolom 1: [tinggi] Penugasan password dengan nilai (password-assignment)
    -> pass***************123"

Ringkasan: 3 temuan (3 tingkat tinggi, 0 tingkat sedang).
Hapus atau pindahkan rahasia itu ke variabel lingkungan / secret manager sebelum commit.
```

Potongan rahasia yang ditampilkan selalu disensor (hanya 4 karakter awal
dan 4 karakter akhir), jadi laporan aman dibagikan.

Pindai satu berkas atau direktori tertentu:

```bash
$ python3 -m repoguard pindai config.py   # 3 temuan, keluar dengan kode 1
$ python3 -m repoguard pindai src/        # Bersih — tidak ada rahasia yang ditemukan. Aman untuk commit.
```

Kode keluar 1 inilah yang membuat RepoGuard cocok dipasang sebagai git
hook pre-commit: commit otomatis batal saat ada rahasia.

Lihat semua pola yang dipindai:

```bash
$ python3 -m repoguard pola
RepoGuard memindai 15 pola bernama + detektor entropi:

  aws-access-key               [tinggi] AWS Access Key ID
  aws-secret-key               [tinggi] AWS Secret Access Key
  github-token                 [tinggi] Token GitHub (classic / OAuth / user-to-server)
  github-fine-grained-token    [tinggi] Token GitHub fine-grained (github_pat_)
  gitlab-token                 [tinggi] Token GitLab (glpat-)
  slack-token                  [tinggi] Token Slack (xoxb / xoxp / xoxa / xoxr / xoxs)
  private-key                  [tinggi] Kunci privat (PEM)
  google-api-key               [tinggi] Kunci API Google (AIza...)
  stripe-key                   [tinggi] Kunci Stripe (sk_live / sk_test / rk_...)
  telegram-bot-token           [tinggi] Token bot Telegram
  jwt                          [tinggi] JSON Web Token (JWT)
  database-url-password        [tinggi] URL basis data yang mengandung password
  password-assignment          [tinggi] Penugasan password dengan nilai
  api-key-assignment           [tinggi] Penugasan API key / client secret dengan nilai panjang
  bearer-token                 [tinggi] Header Authorization Bearer <redacted> token panjang

  high-entropy-string         [sedang] String ber-entropi tinggi (kemungkinan token acak)
```

## Keluaran JSON (`--json`)

Untuk CI dan perkakas lain, `pindai --json` mencetak satu objek JSON
(kode keluar tetap 0/1/2). Contoh di atas, dijalankan ulang dengan
`--json`, menghasilkan persis seperti ini:

```bash
$ python3 -m repoguard pindai --json config.py
{
  "bersih": false,
  "jumlah": 3,
  "temuan": [
    {
      "berkas": "config.py",
      "baris": 2,
      "kolom": 22,
      "pola": "aws-access-key",
      "deskripsi": "AWS Access Key ID",
      "tingkat": "tinggi",
      "potongan": "AKIA************MPLE"
    },
    {
      "berkas": "config.py",
      "baris": 3,
      "kolom": 17,
      "pola": "github-token",
      "deskripsi": "Token GitHub (classic / OAuth / user-to-server)",
      "tingkat": "tinggi",
      "potongan": "ghp_********************************AAAA"
    },
    {
      "berkas": "config.py",
      "baris": 4,
      "kolom": 1,
      "pola": "password-assignment",
      "deskripsi": "Penugasan password dengan nilai",
      "tingkat": "tinggi",
      "potongan": "pass***************123\""
    }
  ],
  "ringkasan": {
    "tinggi": 3,
    "sedang": 0
  }
}
```

Berkas yang bersih menghasilkan `{"bersih": true, "jumlah": 0,
"temuan": [], "ringkasan": {"tinggi": 0, "sedang": 0}}` dengan kode
keluar 0.

## Pola kustom (`--pola`)

Punya format rahasia sendiri yang tidak ada di 15 pola bawaan?
Tulis di berkas JSON dengan format berikut (nilai contoh dokumentasi,
BUKAN rahasia asli):

```json
{
  "pola": [
    {
      "nama": "token-internal",
      "regex": "INTERNAL-[A-Z0-9]{16}",
      "deskripsi": "Token internal perusahaan",
      "tingkat": "tinggi"
    }
  ]
}
```

Lalu pindai dengan flag `--pola` (boleh dipakai berulang untuk
beberapa berkas). Pola kustom dipindai bersama 15 pola bawaan dan
detektor entropi:

```bash
$ cat internal.py
api_internal = "INTERNAL-ABCDEFGHIJKLMNOP"

$ python3 -m repoguard pindai --pola pola-saya.json internal.py
PERINGATAN: 1 kemungkinan rahasia ditemukan di 1 berkas.

internal.py
  baris 1, kolom 17: [tinggi] Token internal perusahaan (token-internal)
    -> INTE*****************MNOP

Ringkasan: 1 temuan (1 tingkat tinggi, 0 tingkat sedang).
Hapus atau pindahkan rahasia itu ke variabel lingkungan / secret manager sebelum commit.
```

Aturan berkas pola: `nama` wajib unik dan tidak boleh sama dengan
nama pola bawaan; `regex` harus bisa dikompilasi; `tingkat` hanya
boleh `tinggi` atau `sedang`. Berkas yang tidak ada, JSON yang tidak
valid, atau aturan yang dilanggar ditolak dengan pesan ramah dan kode
keluar 2 — pemindaian tidak jalan setengah-setengah.

## Pindai perubahan staged (`--staged`)

Saat commit, yang penting hanyalah perubahan yang akan ikut
ter-commit. `pindai --staged` memindai hanya baris yang sudah
di-`git add`, berdasarkan `git diff --cached` — berkas yang belum
di-stage tidak ikut dipindai:

```bash
$ git add a.py
$ python3 -m repoguard pindai --staged
PERINGATAN: 1 kemungkinan rahasia ditemukan di 1 berkas.

a.py
  baris 2, kolom 10: [tinggi] Token GitHub (classic / OAuth / user-to-server) (github-token)
    -> ghp_********************************AAAA

Ringkasan: 1 temuan (1 tingkat tinggi, 0 tingkat sedang).
Hapus atau pindahkan rahasia itu ke variabel lingkungan / secret manager sebelum commit.
```

Nomor baris temuan adalah nomor baris di berkas yang baru. Di luar
repo git (atau bila `git` tidak tersedia), perintah ini menolak
dengan pesan ramah dan kode keluar 2. Flag `--pola` tetap berlaku
untuk pemindaian staged. Hook pre-commit yang dipasang RepoGuard
juga memakai mode ini, jadi hook hanya memeriksa perubahanmu —
bukan seluruh riwayat repo.

## Yang dipindai

- **15 pola bernama** (lihat `repoguard pola` di atas): kunci AWS,
  token GitHub/GitLab/Slack, kunci privat PEM, kunci API Google dan
  Stripe, token bot Telegram, JWT, URL basis data berpassword,
  penugasan `password` / `api_key` / `secret`, dan header
  `Authorization: Bearer`.
- **Detektor entropi**: string yang dikutip, panjangnya minimal 20
  karakter, dan entropi Shannon-nya ≥ 4,5 bit per karakter dicurigai
  sebagai token acak yang formatnya tidak dikenal.
- **Yang dilewati**: direktori `.git`, `node_modules`, `__pycache__`,
  `.venv`, `dist`, `build`, dan kawan-kawan; berkas biner (gambar, arsip,
  executable, `.pyc`, dan sejenisnya).
- **Lockfile dilewati**: `package-lock.json`, `yarn.lock`,
  `pnpm-lock.yaml`, `composer.lock`, `Pipfile.lock`, `poetry.lock`,
  `Gemfile.lock`, `go.sum`, `Cargo.lock`, dan lockfile sejenis tidak
  dipindai saat memindai direktori (hash paket di dalamnya bukan
  rahasia). Jalur lockfile yang disebut eksplisit tetap dipindai.
- **Baris integrity dilewati**: baris `"integrity": "sha512-..."` (juga
  `sha256`/`sha384`) dilewati di berkas apa pun — hash publik paket npm,
  bukan rahasia.

## Mengabaikan berkas (`.repoguardignore`)

Ada berkas yang memang berisi contoh rahasia, misalnya data latih atau
dokumen? Tulis polanya di `.repoguardignore` di root proyek, satu pola
glob per baris (baris kosong dan `#` komentar diabaikan):

```
# contoh .repoguardignore
*.log
data-contoh/
fixtures/*.csv
```

- Pola tanpa `/` (mis. `*.log`) cocok dengan nama berkas di kedalaman
  mana pun; pola dengan `/` cocok dengan path relatif dari root pindai;
  pola yang diakhiri `/` mengabaikan satu direktori beserta isinya.
- Pola yang tidak valid (mis. `[a-` yang kurungnya tak tertutup)
  dilewati dengan peringatan — pemindaian tetap jalan.
- Pola tambahan bisa diberikan langsung dari CLI, boleh berulang:

```bash
$ python3 -m repoguard pindai --abaikan '*.log' --abaikan 'data-contoh/'
Bersih — tidak ada rahasia yang ditemukan. Aman untuk commit.
```

## Pasang sebagai git hook

Sekali pasang, setiap commit otomatis dipindai — commit batal sendiri
kalau ada rahasia:

```bash
$ python3 -m repoguard pasang-hook
Hook pre-commit RepoGuard terpasang di /home/pengguna/proyekku/.git/hooks/pre-commit. Mulai sekarang commit akan batal otomatis kalau ada rahasia yang terdeteksi.
```

Kalau sudah ada hook pre-commit lain, RepoGuard tidak menimpanya
(supaya hook lamamu aman); pakai `--timpa` kalau memang mau
menggantinya. Hook yang dipasang memindai perubahan staged
(`pindai --staged`), jadi hanya perubahan yang akan di-commit yang
diperiksa. Di luar repo git, perintah ini menolak dengan pesan
yang ramah. Lepas hook kapan saja dengan menghapus berkas
`.git/hooks/pre-commit`.

## Menjalankan test

```bash
$ python3 -m unittest discover -s tests
Ran 64 tests in 2.744s

OK
```

64 test mencakup: setiap pola bernama menemukan contoh aslinya dan
tidak menemukan teks bersih, entropi Shannon, sensor potongan,
pemindaian berkas/direktori, direktori dan berkas biner yang dilewati,
lockfile dan baris integrity yang dilewati, pola kustom dari berkas
JSON (termasuk validasi yang ditolak), pemindaian staged via
`git diff --cached`, serta CLI end-to-end (temuan → keluar 1, bersih
→ keluar 0, jalur tak ada → keluar 2, `pola`, `--version`, `--json`).

## Rencana

- [x] Day-1: pola rahasia + mesin pemindai + CLI `pindai`
- [x] Day-1: daftar abaikan (`.repoguardignore`), perintah `pasang-hook`
- [x] Day-1: unit test + README lengkap (versi 0.1.0)
- [x] Day-2: mode `--json` untuk keluaran yang bisa dibaca mesin
- [x] Day-2: pola kustom dari berkas
- [x] Day-2: pemindaian `git diff --cached` (hanya perubahan yang akan di-commit)
- [x] Day-2: lockfile dan baris integrity dilewati (versi 0.2.0)

## Lisensi

MIT — lihat `LICENSE`.

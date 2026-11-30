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
repoguard 0.1.0
```

## Perintah

| Perintah | Fungsi | Kode keluar |
| --- | --- | --- |
| `repoguard pindai [JALUR]` | Pindai satu berkas atau direktori (bawaan: direktori kerja `.`) | 0 bersih, 1 ada temuan, 2 jalur tak ada / pola abaikan tak valid |
| `repoguard pindai --abaikan POLA` | Tambah pola glob yang dilewati (boleh berulang) | sama seperti `pindai` |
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
menggantinya. Di luar repo git, perintah ini menolak dengan pesan
yang ramah. Lepas hook kapan saja dengan menghapus berkas
`.git/hooks/pre-commit`.

## Menjalankan test

```bash
$ python3 -m unittest discover -s tests
Ran 34 tests in 0.613s

OK
```

34 test mencakup: setiap pola bernama menemukan contoh aslinya dan
tidak menemukan teks bersih, entropi Shannon, sensor potongan,
pemindaian berkas/direktori, direktori dan berkas biner yang dilewati,
serta CLI end-to-end (temuan → keluar 1, bersih → keluar 0, jalur tak
ada → keluar 2, `pola`, `--version`).

## Rencana

- [x] Day-1: pola rahasia + mesin pemindai + CLI `pindai`
- [x] Day-1: daftar abaikan (`.repoguardignore`), perintah `pasang-hook`
- [x] Day-1: unit test + README lengkap (versi 0.1.0)
- [ ] Day-2: mode `--json` untuk keluaran yang bisa dibaca mesin
- [ ] Day-2: pola kustom dari berkas
- [ ] Day-2: pemindaian `git diff --cached` (hanya perubahan yang akan di-commit)

## Lisensi

MIT — lihat `LICENSE`.

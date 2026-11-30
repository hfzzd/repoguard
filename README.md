# RepoGuard

Pemindai rahasia pre-commit untuk developer Indonesia — cegah API key,
token, dan password bocor ke Git sebelum terlambat.

Sekali rahasia ter-commit ke GitHub, ia tidak lagi rahasia: riwayat Git
menyimpannya selamanya, bot pemindai menemukannya dalam hitungan menit,
dan menggantinya berarti memutar semua kredensial yang bocor. RepoGuard
memindai berkasmu sebelum commit dan berteriak kalau ada yang mencurigakan.

## Cara pakai

Pindai direktori kerja saat ini:

```bash
$ python3 -m repoguard pindai
```

Pindai satu berkas atau direktori tertentu:

```bash
$ python3 -m repoguard pindai config.py
$ python3 -m repoguard pindai src/
```

Kalau ditemukan rahasia, RepoGuard keluar dengan kode 1 — jadi bisa
dipasang sebagai git hook pre-commit dan commit otomatis batal.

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
```

## Pasang sebagai git hook

Sekali pasang, setiap commit otomatis dipindai — commit batal sendiri
kalau ada rahasia:

```bash
$ python3 -m repoguard pasang-hook
Hook pre-commit RepoGuard terpasang di .git/hooks/pre-commit. ...
```

Kalau sudah ada hook pre-commit lain, RepoGuard tidak menimpanya
(supaya hook lamamu aman); pakai `--timpa` kalau memang mau
menggantinya. Lepas hook kapan saja dengan menghapus berkas
`.git/hooks/pre-commit`.

## Yang dipindai (Day-1)

- Kunci AWS (Access Key ID + Secret Access Key)
- Token GitHub, GitLab, dan Slack
- Kunci privat (PEM: `-----BEGIN ... PRIVATE KEY-----`)
- Token JWT
- Kunci API Google dan Stripe
- Token bot Telegram
- URL basis data yang mengandung password
- Penugasan `password` / `api_key` / `secret` dengan nilai panjang
- String ber-entropi tinggi (kemungkinan token acak)

## Rencana

- [x] Day-1: pola rahasia + mesin pemindai + CLI `pindai`
- [x] Day-2: daftar abaikan (`.repoguardignore`), perintah `pasang-hook`
- [ ] Day-2: unit test

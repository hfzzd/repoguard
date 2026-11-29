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
- [ ] Day-2: daftar abaikan (`.repoguardignore`), perintah `pasang-hook`, unit test

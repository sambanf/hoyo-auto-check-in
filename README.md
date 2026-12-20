# HoYoLAB Auto Daily Check-In (Genshin Impact, Honkai: Star Rail & Zenless Zone Zero)

Script Python 3.12 (tanpa external dependency) untuk auto daily check-in **Genshin Impact**, **Honkai: Star Rail**, dan **Zenless Zone Zero** di HoYoLAB.

Fitur utama:
- Check-in otomatis **Genshin Impact**, **Honkai: Star Rail**, & **Zenless Zone Zero** dalam sekali jalan.
- Jeda acak awal **5–45 detik**.
- **Auto retry 5–10 menit** (default maksimal 2x retry) khusus untuk game yang gagal akibat error jaringan/server (jika cookie expired `retcode -100`, langsung kirim alert tanpa menunggu retry).
- Konfigurasi via file `.env` lokal (`chmod 600`) yang mudah diperbarui lewat SSH.
- Notifikasi opsional ke **Telegram** (atau Discord/Slack webhook) saat gagal/cookie expired (dan opsional saat sukses).

---

## 1. Ambil Cookie HoYoLAB

1. Login ke [HoYoLAB](https://www.hoyolab.com/) lewat browser (akun yang sama untuk Genshin Impact, Honkai: Star Rail & Zenless Zone Zero).
2. Buka **DevTools** (`F12`) -> tab **Application** (Chrome/Edge) atau **Storage** (Firefox).
3. Pilih **Cookies** -> `https://www.hoyolab.com`.
4. Salin nilai `ltuid_v2` dan `ltoken_v2`, lalu gabungkan dengan format:
   ```text
   ltuid_v2=<nilai_ltuid_v2>; ltoken_v2=<nilai_ltoken_v2>
   ```

---

## 2. Instalasi di Server Linux (via SSH)

### Step 1: Login SSH & cek Python
```bash
ssh user@ip-server-kamu
python3 --version
```
*(Pastikan Python 3.12 atau minimal 3.10+ tersedia. Jika belum ada di Ubuntu/Debian: `sudo apt update && sudo apt install -y python3 git`.)*

### Step 2: Clone repository
```bash
git clone <URL_REPO_KAMU> ~/HoyoAutoCheckin
cd ~/HoyoAutoCheckin
```

### Step 3: Buat file `.env` & amankan permission
```bash
cp .env.example .env
chmod 600 .env
nano .env
```
Isi `HOYOLAB_COOKIE` dengan cookie dari langkah 1.

**Opsional — Setup Notifikasi Telegram:**
1. Chat ke `@BotFather` di Telegram -> kirim `/newbot` -> salin **Bot Token** ke `TELEGRAM_BOT_TOKEN`.
2. Chat ke bot yang baru kamu buat lalu klik **Start** (wajib agar bot bisa mengirim pesan ke kamu).
3. Chat ke `@userinfobot` untuk melihat **Id** kamu -> salin ke `TELEGRAM_CHAT_ID`.
4. Jika ingin dapat laporan harian juga saat sukses (tidak hanya saat error), ubah `NOTIFY_ON_SUCCESS=true`.

Simpan file `.env` (`Ctrl+O`, `Enter`, `Ctrl+X`).

### Step 4: Uji coba jalankan manual
```bash
python3 ~/HoyoAutoCheckin/checkin.py
```
Pastikan muncul log sukses (atau *"Sudah check-in hari ini"*) untuk **Genshin Impact**, **Honkai: Star Rail**, dan **Zenless Zone Zero**.

---

## 3. Setup Crontab

### Step 1: Cek timezone server & lokasi binary Python
```bash
timedatectl | grep "Time zone"
which python3
```
*(Biasanya `/usr/bin/python3`.)*

### Step 2: Buka crontab
```bash
crontab -e
```

### Step 3: Tambahkan jadwal harian
- Jika timezone server **UTC** (jadwal `15 18 * * *` = **01:15 WIB**):
  ```cron
  15 18 * * * /usr/bin/python3 /home/USER_KAMU/HoyoAutoCheckin/checkin.py >> /home/USER_KAMU/HoyoAutoCheckin/checkin.log 2>&1
  ```
- Jika timezone server **Asia/Jakarta (WIB)** (jadwal `15 1 * * *` = **01:15 WIB**):
  ```cron
  15 1 * * * /usr/bin/python3 /home/USER_KAMU/HoyoAutoCheckin/checkin.py >> /home/USER_KAMU/HoyoAutoCheckin/checkin.log 2>&1
  ```

> Ganti `/home/USER_KAMU` dengan hasil perintah `echo $HOME` di server kamu.

### Step 4: Verifikasi crontab & cek log
```bash
crontab -l
tail -n 30 ~/HoyoAutoCheckin/checkin.log
```

---

## 4. Cara Update Cookie via SSH (Saat Expired)

Jika nanti muncul alert cookie expired (`retcode=-100`), cukup login SSH dan edit `.env`:
```bash
nano ~/HoyoAutoCheckin/.env
python3 ~/HoyoAutoCheckin/checkin.py
```


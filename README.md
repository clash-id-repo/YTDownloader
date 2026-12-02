# YT Downloader — Android + Termux starter

Starter source untuk aplikasi Android Premium Dark dengan backend Python di Termux.
Backend memakai yt-dlp dan FFmpeg. Gunakan hanya untuk konten yang Anda miliki atau
memiliki izin untuk diunduh.

## 1. Setup Termux (di Xiaomi Pad 6)

```bash
pkg update && pkg upgrade -y
pkg install python ffmpeg -y
python -m pip install --upgrade pip
termux-setup-storage
mkdir -p ~/YTDownloader/server
```

Salin folder `server` ke `~/YTDownloader/server`, lalu:

```bash
cd ~/YTDownloader/server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -U yt-dlp
cp config.env.example config.env
```

Edit `config.env` dan isi `API_KEY` dengan rahasia acak yang panjang.
Pastikan `DOWNLOAD_DIR` mengarah ke folder penyimpanan Android yang diizinkan.
Jalankan:

```bash
uvicorn main:app --host 0.0.0.0 --port 8787
```

Jangan membuka port 8787 ke internet publik. Untuk perangkat lain gunakan Wi-Fi
LAN tepercaya atau VPN privat seperti Tailscale. Masukkan IP Pad 6 dan API Key
pada aplikasi.

## 2. Build APK

Buka folder `android` menggunakan Android Studio, tunggu Gradle Sync, lalu
Build > Build Bundle(s) / APK(s) > Build APK(s).

## 3. Catatan versi starter

- Satu worker download aktif pada satu waktu.
- Batch maksimal 100 URL.
- MP3 dan MP4 hingga 720p.
- Antrean dan riwayat tersimpan di SQLite.
- Progress berasal dari progress-template yt-dlp dan dipolling oleh UI.
- Tombol pause/resume, notifikasi background, pemilihan folder melalui SAF,
  pairing QR, dan pengelolaan izin storage adalah tahap lanjutan.
- Untuk koneksi perangkat lain, gunakan alamat LAN/VPN server dan API Key.

## 4. Batasan penting

Versi ini adalah source starter untuk diuji dan dikembangkan, bukan APK hasil
kompilasi. Android Studio/Android SDK diperlukan untuk menghasilkan APK.
Backend perlu diuji di perangkat Termux sebelum dipakai sehari-hari.


## 5. Build APK dengan GitHub Actions (public repository)

1. Buat repository GitHub baru bernama `YTDownloader` dan pilih **Public**.
2. Upload seluruh isi folder proyek ini ke root repository (folder `.github` harus ikut ter-upload).
3. Pastikan branch utama bernama `main` atau `master`.
4. Buka tab **Actions** di repository. Jika diminta, aktifkan GitHub Actions.
5. Workflow **Build Android APK** berjalan otomatis saat push atau dapat dijalankan lewat **Run workflow**.
6. Setelah workflow hijau, buka detail run > **Artifacts** > unduh `yt-downloader-apks`.
7. Ekstrak ZIP artifact. Di dalamnya tersedia APK debug dan release.

### Catatan signing

Workflow ini menghasilkan:
- `app-debug.apk`: ditandatangani otomatis dengan debug key; cocok untuk instalasi dan pengujian.
- `app-release-unsigned.apk`: release build tetapi **belum ditandatangani**, sehingga Android tidak dapat memasangnya langsung.

Untuk release yang bisa dipasang dan diperbarui secara konsisten, buat keystore milik sendiri dan simpan keystore/password sebagai GitHub Actions Secrets. Jangan commit keystore atau password ke repository public. Signing permanen akan menjadi langkah konfigurasi berikutnya.

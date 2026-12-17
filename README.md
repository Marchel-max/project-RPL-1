# AutoServis - SaaS Manajemen Stok & Kasir UMKM (Freemium POS)

**AutoServis** adalah platform digital berbasis B2B SaaS (*Software-as-a-Service*) yang dirancang untuk membantu pemilik UMKM (toko kelontong, minimarket, toko baju, bengkel, hingga penyedia jasa) mendigitalisasi operasional harian. 

Aplikasi ini menggunakan model bisnis **Freemium** untuk mengelola inventaris produk fisik dan layanan, memproses transaksi kasir (Point of Sale / POS), menghasilkan nota otomatis, serta menyajikan laporan omzet secara *real-time*.

---

## 🎯 Model Bisnis Freemium & Monetisasi

Aplikasi ini dirancang dengan sistem berlangganan (*Subscription Model*) berbasis multi-tenant dengan perbedaan fitur yang jelas antara Paket Gratis dan Paket Pro:

1. **Paket Free (Gratis Seumur Hidup):**
   - Ideal untuk usaha mikro/baru merintis.
   - Maksimal **100 jenis item inventaris**.
   - Batas transaksi maksimal **50 transaksi / hari** (reset otomatis setiap hari).
   - Cetak nota/struk belanja **disertai watermark** (misal: *"Printed with AutoServis Free"*).

2. **Paket Pro (Berlangganan Bulanan / Tahunan):**
   - Ideal untuk bisnis yang sedang berkembang pesat.
   - **Unlimited** jenis item inventaris (tanpa batas).
   - **Unlimited** transaksi harian (tanpa batas harian/bulanan).
   - Cetak nota/struk belanja **tanpa watermark** (bebas kustomisasi nama & logo toko sendiri).
   - Akses penuh ke laporan penjualan lanjutan dan ekspor data.

---

## ✨ Fitur Utama

- **Authentication & Multi-Tenant:** Isolasi data aman antar toko berbasis `user_id` dan manajemen sesi login/register.
- **Manajemen Produk & Layanan (Unified Inventory):** Pembedaan otomatis antara barang fisik (potong stok) dan layanan/jasa (non-stok).
- **POS / Kasir Interaktif:** Keranjang belanja cepat, pencarian barang, dan checkout dengan otomatisasi pemotongan stok.
- **Generasi Nota Otomatis & Dynamic Watermark:** Pembuatan nomor transaksi unik berformat `INV-YYYYMMDDHHMMSS` dengan rendering watermark otomatis khusus akun Free.
- **Laporan Omzet & Ringkasan Penjualan:** Dashboard riwayat transaksi beserta detail nota belanja.
- **Riwayat Stok & Perubahan Barang:** Catatan barang masuk, penjualan, penyesuaian stok, perubahan data, dan penghapusan; tersedia filter barang dan tanggal.
- **Freemium Feature Gate:** Validasi otomatis batas limit penggunaan item, transaksi harian, dan fitur cetak nota.

---

## 🛠️ Tech Stack

- **Frontend:** HTML5, Tailwind CSS (via CDN), Vanilla JavaScript, Jinja2 Template Engine
- **Backend:** Python 3.x, Flask Framework
- **Database:** MySQL / MariaDB
- **Database Driver:** `mysql-connector-python`
- **Security:** `Werkzeug.security` (Password Hashing), Flask Session Management
- **Environment Management:** `python-dotenv`

---

## 🗄️ Database Schema (Multi-Tenant)

Aplikasi ini menggunakan tabel utama di MySQL (`autoservis`):

1. **`users`** (Data Toko & Langganan SaaS)
   - `id` (INT, Primary Key, Auto Increment)
   - `nama_toko` (VARCHAR(100))
   - `email` (VARCHAR(100), Unique)
   - `password_hash` (VARCHAR(255))
   - `plan_type` (ENUM('free', 'pro'), Default: 'free')
   - `expired_date` (DATE, Nullable)
   - `created_at` (TIMESTAMP, Default: CURRENT_TIMESTAMP)

2. **`inventory`** (Katalog Barang & Layanan per Toko)
   - `id` (INT, Primary Key, Auto Increment)
   - `user_id` (INT, Foreign Key -> `users.id`)
   - `kode_barang` (VARCHAR(50))
   - `nama_barang` (VARCHAR(150))
   - `tipe` (ENUM('sparepart', 'jasa'), Default: 'sparepart')
   - `stok` (INT, Default: 0)
   - `stok_minimal` (INT, Default: 5)
   - `harga_beli` (DECIMAL(12, 2), Default: 0.00)
   - `harga_jual` (DECIMAL(12, 2))
   - `created_at` (TIMESTAMP, Default: CURRENT_TIMESTAMP)

3. **`transactions`** (Header Nota Transaksi)
   - `id` (INT, Primary Key, Auto Increment)
   - `user_id` (INT, Foreign Key -> `users.id`)
   - `no_nota` (VARCHAR(50), Unique, Format: `INV-YYYYMMDDHHMMSS`)
   - `nama_pelanggan` (VARCHAR(100), Default: 'Umum')
   - `total_harga` (DECIMAL(12, 2))
   - `created_at` (TIMESTAMP, Default: CURRENT_TIMESTAMP)

4. **`transaction_details`** (Rincian Item Transaksi)
   - `id` (INT, Primary Key, Auto Increment)
   - `transaction_id` (INT, Foreign Key -> `transactions.id`)
   - `inventory_id` (INT, Foreign Key -> `inventory.id`)
   - `jumlah` (INT)
   - `harga_satuan` (DECIMAL(12, 2))
   - `subtotal` (DECIMAL(12, 2))

5. **`inventory_history`** (Riwayat Stok dan Perubahan Item)
   - Menyimpan nama item, jenis perubahan, stok sebelum/sesudah, keterangan, pengguna pencatat, dan waktu perubahan.
   - Dibuat otomatis saat halaman riwayat atau proses pencatatan stok pertama kali digunakan.
   - Catatan lama tetap tersedia meskipun item inventaris dihapus.
   - Riwayat dimulai sejak fitur ini digunakan; perubahan sebelum itu tidak dibuat ulang.

---

## 🚀 Cara Memulai (Setup & Instalasi)

### 1. Prasyarat
- Python 3.8 atau lebih baru
- MySQL Server / MariaDB (XAMPP / Laragon / Standalone)

### 2. Persiapan Database
1. Buka MySQL client / phpMyAdmin.
2. Buat database baru:
   ```sql
   CREATE DATABASE autoservis;
   ```

### 3. Menjalankan Secara Lokal
1. Salin `.env.example` menjadi `.env`, lalu sesuaikan konfigurasi MySQL.
2. Isi `SECRET_KEY` dengan nilai acak yang hanya digunakan di komputer kamu.
3. Pasang dependency dan jalankan aplikasi:
   ```bash
   pip install -r requirements.txt
   python Backend/app.py
   ```
4. Buka `http://localhost:5000`.

Database harus sudah berisi tabel yang digunakan aplikasi. Jika database lokal
sudah terisi, ekspor database tersebut untuk dipindahkan ke database hosting.

## 🌐 Deploy Gratis: Render + TiDB Cloud

Konfigurasi ini menggunakan Render Free untuk menjalankan Flask dan TiDB Cloud
Starter untuk database yang kompatibel dengan protokol MySQL.

1. Buat cluster TiDB Cloud Starter, lalu siapkan database dan tabel aplikasi
   (impor dump dari MySQL lokal bila ingin membawa data yang sudah ada).
2. Di TiDB Cloud, buka **Connect** dan catat host, port, username, dan password.
   Jangan unggah password atau file `.env` ke GitHub.
3. Push repository ke GitHub, lalu buat **Web Service** di Render dari repository itu.
4. Gunakan pengaturan berikut:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `gunicorn --bind 0.0.0.0:$PORT --chdir Backend app:app`
5. Tambahkan environment variables di Render:
   - `SECRET_KEY`: buat nilai acak baru dan rahasiakan.
   - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`: isi dari detail
     koneksi TiDB Cloud.
   - `MYSQL_DATABASE`: nama database yang berisi tabel AutoServis.
   - `MYSQL_SSL_CA`: `/etc/ssl/certs/ca-certificates.crt` untuk verifikasi TLS
     TiDB Cloud pada Linux.
6. Deploy dan cek log Render jika koneksi database gagal.

Pada Vercel, aplikasi memakai CA bundle dari `certifi` untuk koneksi TLS jika
`MYSQL_SSL_CA` tidak diisi. Jika variabel itu diisi, nilainya harus menunjuk
ke file CA yang memang tersedia di runtime Vercel.

Render Free akan menidurkan web service setelah tidak aktif, sehingga kunjungan
pertama setelah jeda bisa memerlukan waktu untuk bangun. Kuota dan paket gratis
dapat berubah; jangan aktifkan layanan berbayar atau penggunaan di luar kuota
gratis.

## Alur Pengembangan P11

Branch yang digunakan:

- `v1.0`: versi rilis awal.
- `v1.0_dev`: pengembangan fitur dan perbaikan bug.
- `staging`: lingkungan persiapan rilis yang menjalankan verifikasi 200 unit test.
- `v1.1`: branch versi berikutnya.

Workflow GitHub Actions `.github/workflows/p11.yml` berjalan untuk push dan pull
request ke branch `v1.0`, `v1.0_dev`, `staging`, dan `v1.1`. Workflow:

1. Menjalankan 200 unit test dengan `pytest`.
2. Menghasilkan laporan test sebagai artifact GitHub Actions.
3. Menjalankan build/compile Python hanya jika semua test lulus.
4. Menjalankan deployment ke staging/live hanya jika test dan build lulus.

### Respons ketika ada unit test gagal

- Status job test menjadi merah dan job build/deploy tidak dijalankan.
- Branch tidak boleh digabung ke `staging` atau `v1.1`.
- Perbaiki bug pada `v1.0_dev`, jalankan test lagi, lalu buat pull request baru.
- Deployment lama tetap dipertahankan; versi baru tidak menggantikan live.

Tambahkan `RENDER_DEPLOY_HOOK_URL` pada GitHub Actions secret untuk mengaktifkan
deployment otomatis. Jika secret belum tersedia, job deployment dilewati dengan
status aman. End point `GET /health` dapat dipakai sebagai pemeriksaan live:

```text
{"status":"ok"}
```

Untuk bukti progress, ambil screenshot tab Actions yang menampilkan:
`Test 200 UT` hijau, build hijau, hasil deployment, dan/atau halaman `/health`.

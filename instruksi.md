# Panduan Launch & Pengujian Fitur — Brocode Management System (`instruksi.md`)

Dokumen ini berisi panduan langkah-per-langkah untuk menjalankan (**launch**) aplikasi **Brocode Management System (Odoo 18.0)** serta cara menguji seluruh fitur fungsional (**FR-01 s.d. FR-19**) dan seluruh perbaikan **P0, P1, P2, dan P3**.

---

## Bagian 1: Cara Launch Aplikasi

### A. Prasyarat
Pastikan perangkat sudah terpasang:
- **Docker** & **Docker Compose** (pastikan Docker Desktop aktif)
- **Python 3.10+** (untuk menjalankan pengujian otomatis)

### B. Launch Lingkungan Development / Demo (Lokal)
1. Buka terminal di root folder project (`IF3141-odoo-K03-G03`).
2. Salin berkas konfigurasi environment jika belum ada:
   - **Linux / macOS / Git Bash:**
     ```bash
     cp .env.example .env
     ```
   - **Windows PowerShell:**
     ```powershell
     Copy-Item .env.example .env
     ```
3. Jalankan container PostgreSQL (`brocode_db`) dan Odoo 18 (`brocode_web`):
   ```bash
   docker compose up -d
   ```
4. Pantau log hingga inisialisasi & upgrade modul `brocode_barbershop` selesai (~45–60 detik pertama kali):
   ```bash
   docker compose logs -f web
   ```
   Tunggu hingga muncul log `odoo.modules.loading: Modules loaded.` lalu tekan `Ctrl + C`.
5. **Jika Anda baru saja menerapkan pembaruan kode/XML pada database yang sudah pernah jalan sebelumnya**, lakukan restart agar Odoo menjalankan `-u brocode_barbershop`:
   ```bash
   docker compose restart web
   ```
   *(Atau jika ingin mulai dari database benar-benar bersih beserta data seed terbaru: `docker compose down -v && docker compose up -d`.)*

6. Akses aplikasi melalui browser:
   - **Portal Pelanggan (Self-Service):** `http://localhost:8069/portal`
   - **Backend ERP Odoo (Login Staf/Manajemen):** `http://localhost:8069/web/login`

### C. Launch Lingkungan Produksi (TLS/HTTPS + Auto-Backup 24 Jam)
1. Siapkan sertifikat SSL (`fullchain.pem` dan `privkey.pem`) di folder `docker/nginx/certs/`.
2. Pastikan `POSTGRES_PASSWORD` sudah diset kuat di `.env` dan `admin_passwd` sudah diganti di `config/odoo.prod.conf.example`.
3. Jalankan stack produksi (`db`, `db_backup` harian otomatis, `web` dengan healthcheck, dan `proxy` Nginx TLS 1.2/1.3):
   ```bash
   docker compose -f docker-compose.prod.yml up -d
   ```

---

## Bagian 2: Kredensial Akun Pengujian

Semua akun berikut menggunakan password default **`brocode123`** pada `http://localhost:8069/web/login`:

| Peran (Role) | Login / Email | Cakupan Cabang |
|---|---|---|
| **Owner** | `owner@brocode.id` | Semua Cabang (HQ) |
| **General Manager** | `gm@brocode.id` | Semua Cabang (HQ) |
| **Manager of HR** | `hr@brocode.id` | Semua Cabang (HQ) |
| **Finance** | `finance@brocode.id` | Semua Cabang (HQ) |
| **Cashier / Head Cashier** | `cashier.du@brocode.id` (Dipatiukur)<br>`cashier.jtg@brocode.id` (Jatinangor)<br>`cashier.dgp@brocode.id` (Dago Pakar) | Terisolasi per Cabang |
| **Barber / Kapster** | `barber.eko@brocode.id` (Dipatiukur)<br>`barber.ahmad@brocode.id` (Jatinangor)<br>`barber.ian@brocode.id` (Dago Pakar) | Terisolasi per Cabang |
| **Customer (Portal)** | Tanpa login di `/portal` (contoh No. WA: `081234567890`) | Publik |

---

## Bagian 3: Menjalankan Pengujian Otomatis (77 Test Cases)

Jalankan perintah berikut di root project untuk memverifikasi seluruh Unit Test (60), Integration Test (11), dan E2E Test (6):
```bash
python3 scripts/run_tests.py
```
**Hasil yang diharapkan:**
- Seluruh **77 pengujian otomatis** berstatus **`SUCCESS [OK]`** dengan `Failures: 0 | Errors: 0` dan *exit code* `0`.
- Anda juga dapat menjalankan per tier:
  - `python3 scripts/run_tests.py --suite unit`
  - `python3 scripts/run_tests.py --suite integration`
  - `python3 scripts/run_tests.py --suite e2e`

---

## Bagian 4: Langkah-per-Langkah Pengujian Manual Fitur

### 1. Portal Pelanggan: Booking, Reschedule, Batal & Profil (`FR-01`–`FR-04`)
1. Buka `http://localhost:8069/portal`.
2. **Tab "Pesan Jadwal" (`FR-01`):**
   - Pilih Cabang (misal *Brocode Dipatiukur*), Paket Layanan (misal *Gentleman Cut & Styling* 45 menit), Kapster, dan Tanggal (antara hari ini s.d. H+14).
   - Klik salah satu slot jam kosong, isi Nama Lengkap dan Nomor WA valid (`081234567890`).
   - Klik **Kunci Slot Waktu (5 Menit)** -> perhatikan timer hitung mundur berjalan dan kode booking (`BC-YYYYMMDD-XXXX`) muncul.
   - Klik **Konfirmasi Pemesanan Resmi** -> status berubah menjadi `Confirmed`.
   - **Uji Batas & Anti-Double-Booking:** Coba buka tab browser lain dan pilih slot waktu yang sama/beririsan durasi pada kapster yang sama -> sistem harus menolak dengan pesan *Collision detected*. Coba pilih tanggal > 14 hari ke depan -> ditolak.
3. **Tab "Cek / Reschedule / Batal" (`FR-02` & `FR-03`):**
   - Masukkan Kode Booking dan Nomor WA -> klik **Cari Data Pemesanan**.
   - Uji **Reschedule**: pilih tanggal/jam baru yang masuk jam shift kapster -> klik **Ajukan Jadwal Pengganti** (hanya diizinkan maks 1x dan minimal H-2 jam).
   - Uji **Batal**: kosongkan alasan lalu klik **Batalkan Reservasi** -> harus ditolak (*Alasan pembatalan wajib diisi*). Isi alasan lalu batalkan -> status menjadi `Cancelled` dan slot kembali tersedia.
4. **Tab "Profil & Preferensi" (`FR-04` + Keamanan P0):**
   - Masukkan **Kode Booking Terdaftar** dan **Nomor WhatsApp** -> klik **Verifikasi & Muat Profil**.
   - Perbarui Kapster Favorit & Catatan Gaya Rambut -> klik **Simpan Preferensi**.
   - **Uji Proteksi PII:** Coba akses `http://localhost:8069/api/v1/customers/profile?phone_number=081234567890` tanpa `booking_code` dan tanpa login -> harus ditolak dengan HTTP **401 Unauthorized**.
5. **Uji Aksesibilitas (`DR-3`):** Tekan tombol `Tab` berulang kali di `/portal` untuk memastikan fokus keyboard terlihat jelas (`outline` emas) dan zoom browser ke 200% tanpa memotong fungsi utama.

---

### 2. Backend Reservasi: Reschedule/Re-assign Wizard, Preferensi & Auto-NoShow (`FR-01`–`FR-04`)
1. Login sebagai **Cashier** (`cashier.du@brocode.id` / `brocode123`).
2. Buka **Brocode Barbershop → Front Office & Services → Reservations**.
3. Buka salah satu reservasi berstatus `Confirmed`:
   - Pastikan field **Style Preferences** pelanggan dan **Estimated End Time** (`service_end_time`) tampil pada form.
   - Klik tombol **Reschedule / Re-assign** di header -> ubah jam layanan atau pindahkan ke kapster lain di cabang yang sama -> klik **Confirm Reschedule**.
   - Uji pembatalan tanpa mengisi **Cancellation Reason** -> klik **Cancel Booking** -> sistem harus menolak dengan error validasi.
4. Untuk menguji **Auto-NoShow (> 15 menit)**: sebagai GM (`gm@brocode.id`), buka *Settings → Technical → Automation → Scheduled Actions*, cari `Brocode: Mark Overdue Confirmed Reservations as NoShow (FR-01)` lalu klik **Run Manually**.

---

### 3. Jadwal Kapster, Ketidakhadiran & Peringatan Kuota Minimum (`FR-05`, `FR-06`, `FR-07`)
1. Login sebagai **Manager of HR** (`hr@brocode.id` / `brocode123`).
2. Buka **Front Office & Services → Barber Rosters**.
3. Buat shift baru dengan jam tumpang tindih pada kapster dan tanggal yang sama -> sistem harus menolak (*Shift collision detected*).
4. **Uji Ketidakhadiran Kapster (`FR-06`):**
   - Buka jadwal kapster hari ini/masa depan, langsung klik **Report Sick / On Leave (FR-06)** tanpa mengisi alasan/bukti -> sistem harus menolak.
   - Isi **Absence / Leave Reason** dan unggah berkas **Supporting Leave / Medical Proof** (PDF/JPG), lalu klik **Report Sick / On Leave (FR-06)** -> status berubah menjadi `On Leave`, reservasi pelanggan pada jam tersebut otomatis ditandai `Impacted by Absence`, dan pengecekan kuota minimum terpicu.
   - Coba buat jadwal `On Leave` pada tanggal kemarin -> sistem menolak (*cannot be earlier than today*).
5. **Uji Peringatan Kuota Minimum (`FR-07`):**
   - Buka **Master Data → Store Branches**, buka satu cabang, klik **Audit Staffing Quota (FR-07)** -> notifikasi bahaya merah muncul jika jumlah kapster unik aktif hari ini < 4.

---

### 4. Pengadaan Purchase Order & Cetak PDF PO (`FR-08`, `FR-09`, `FR-10`)
1. Login sebagai **Cashier** (`cashier.du@brocode.id`), buka **Inventory & Supply → Purchase Orders → New**.
2. Tambahkan minimal 1 barang dari **Inventory Catalog**, klik **Submit PO**.
3. Login sebagai **General Manager** (`gm@brocode.id`), buka PO tersebut:
   - Klik **Put Under Review** → **Approve PO** → **Mark Ordered**.
   - Klik menu **Print (ikon gear/printer) → Official Purchase Order (PDF)** untuk mengunduh dokumen PDF PO resmi berlogo Brocode.
4. Klik **Confirm Goods Receipt** -> status menjadi `Received` dan cek di **Inventory Catalog** bahwa stok barang bertambah sesuai kuantitas PO.

---

### 5. Klaim Biaya, Validasi Nota & Pemotongan Kas Kecil (`FR-11`, `FR-12`)
1. Login sebagai **Cashier** (`cashier.du@brocode.id`), buka **Store Operations → Petty Cash Claims → New**.
2. Isi cabang, kategori (*Store Supply & Sanitation*), deskripsi, nominal (misal `185000`).
   - **Uji Validasi File:** Coba unggah file `.exe` atau file > 5 MB -> sistem harus menolak.
   - Unggah berkas `.pdf`, `.jpg`, atau `.png` (`<= 5 MB`) -> klik **Submit Claim**.
3. Catat saldo awal **Petty Cash Balance** cabang di **Master Data → Store Branches** (default Rp1.500.000).
4. Login sebagai **Finance** (`finance@brocode.id`):
   - Buka klaim tersebut -> klik **Audit Claim** -> **Approve Claim** -> unggah **Reimbursement Transfer Proof** -> klik **Mark Reimbursed**.
   - Verifikasi `Reimbursed At` dan `Audited By` terisi, serta saldo **Petty Cash Balance** cabang otomatis berkurang Rp185.000 menjadi Rp1.315.000.
   - Coba buat klaim melebihi sisa saldo kas kecil -> saat **Mark Reimbursed**, sistem harus menolak (*Insufficient branch petty cash balance*).

---

### 6. Checklist Kesiapan Toko Opening & Closing (`FR-13`)
1. Login sebagai **Cashier** (`cashier.du@brocode.id`), buka **Store Operations → Store Readiness Checklists → New**.
2. Centang seluruh butir checklist (Kebersihan, Sterilisasi, Modal Kasir, AC/Lampu/Audio, Handuk Bersih), isi `Opening Time` `09:30` -> klik **Confirm Opening**.
   - Verifikasi badge **Opening Punctuality** berstatus `On Time (<= 10:00 WIB)` dan klik **Start Operational**.
3. Ubah `Closing Time` menjadi `21:45` lalu klik **Confirm Closing** tanpa mengisi **Overtime Justification Notes** -> sistem menolak. Isi catatan lembur -> klik **Confirm Closing** -> status menjadi `ClosedOvertime`.

---

### 7. Rapat Bulanan (Immutable + PDF) & Action Items (`FR-14`, `FR-15`)
1. Login sebagai **General Manager** (`gm@brocode.id`), buka **Management & Meetings → Meeting Agendas → New**.
2. Isi Judul, Tanggal (>= hari ini), Lokasi, Peserta, dan Ringkasan Notulen.
3. Klik **Schedule Meeting** → **Start Meeting** → tambahkan baris di tab **Generated Action Items** (PIC, Deskripsi, Deadline >= tanggal rapat).
4. Klik **Finalize & Lock Minutes**:
   - Status berubah ke `Completed` dan `Minutes Locked At` terisi.
   - **Uji Immutability (P0):** Coba ubah field atau status notulen yang sudah `Completed` -> sistem memblokir dengan `UserError`.
   - Klik **Print → Official Meeting Minutes (PDF)** untuk mengunduh risalah rapat resmi.
5. Buka **Management & Meetings → Action Items (Kanban)**:
   - Klik **Start Task**, unggah bukti penyelesaian (bisa `.pdf`, `.xlsx`, atau gambar via `widget="binary"`), klik **Submit for Review**.
   - Sebagai GM/Owner, klik **Approve & Close** (atau **Request Revision** dengan mengisi `Evaluation Notes`).

---

### 8. Dasbor Operasional Cabang & Laporan Eksekutif PDF/Excel (`FR-16`, `FR-17`)
1. Login sebagai **General Manager** (`gm@brocode.id`) atau **Owner** (`owner@brocode.id`).
2. **Dasbor Operasional Cabang (`FR-16`):**
   - Buka **Dashboards & Reporting → Operational Branch Dashboard**.
   - Verifikasi kartu setiap cabang menampilkan 4 metrik utama (*Chair Occupancy %*, *Today's Bookings*, *Store Readiness*, *Active Barbers*) serta banner peringatan merah (*Understaffed Alert*) / kuning (*Low Stock Alert*) jika kondisi terpenuhi.
3. **Laporan Eksekutif PDF & Excel (`FR-17`):**
   - Buka **Dashboards & Reporting → Executive Report (PDF / XLSX)**.
   - Uji tanggal terbalik (`Start Date > End Date`) -> sistem menolak.
   - Pilih periode valid dan biarkan cabang kosong (untuk konsolidasi seluruh cabang) atau pilih 1 cabang.
   - Klik **Export PDF Report** -> mengunduh PDF konsolidasi lengkap dengan *Branch Performance Breakdown*, *Store Readiness On-Time Rate*, dan *Meeting Action Items Completed*.
   - Klik **Export Excel (.xlsx)** -> mengunduh file spreadsheet `.xlsx` siap buka di Microsoft Excel / LibreOffice Calc.

---

### 9. Pengujian Keamanan RBAC, REST API & Audit Trail (`FR-18`, `FR-19`)
1. **Proteksi REST API (P0):**
   Jalankan perintah berikut tanpa sesi login / token — semuanya harus mengembalikan HTTP **401 Unauthorized**:
   ```bash
   curl -i http://localhost:8069/api/v1/expenses
   curl -i http://localhost:8069/api/v1/procurement
   curl -i http://localhost:8069/api/v1/procurement/inventory
   curl -i "http://localhost:8069/api/v1/customers/profile?phone_number=081234567890"
   ```
2. **RBAC Menu & Data (`FR-18`):**
   - Login sebagai **Barber** (`barber.eko@brocode.id`) -> pastikan menu *Petty Cash Claims*, *Purchase Orders*, *Audit Trail & Compliance*, dan *Dashboards & Reporting* tidak dapat diakses.
   - Login sebagai **Cashier** (`cashier.du@brocode.id`) -> pastikan hanya melihat data cabang Dipatiukur dan tidak melihat menu *Audit Trail & Compliance*.
3. **Audit Trail Immutable (`FR-19`):**
   - Login sebagai **Owner** (`owner@brocode.id`), buka **Management & Meetings → Audit Trail & Compliance**.
   - Verifikasi setiap transaksi menampilkan `IP Address`, `Before Value` (`old_value`), dan `After Value` (`new_value`), serta tidak memiliki tombol Create/Edit/Delete (dilindungi ORM + PostgreSQL trigger `trg_brocode_audit_log_immutability`).

---

## Bagian 5: Troubleshooting Singkat

- **Port `8069` atau `5432` sudah digunakan:** Ubah `ODOO_PORT` atau `POSTGRES_PORT` di file `.env`, lalu jalankan `docker compose up -d`.
- **Tampilan/menu baru belum muncul setelah update kode:** Jalankan `docker compose restart web` dan lakukan *hard refresh* browser (`Ctrl + Shift + R`).
- **Ingin mereset seluruh database dari awal:**
  ```bash
  docker compose down -v
  docker compose up -d
  ```

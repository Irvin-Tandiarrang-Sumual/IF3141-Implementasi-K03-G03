# Sistem Informasi — Brocode Management System

## 1. Informasi Kelompok
- **Nama dan Nomor Kelompok**: Cita cita punya perusahaan sendiri - G03
- **Nomor Kelas**: K03
- **Nama dan NIM Anggota Kelompok**:
  1. `13524132` — Dika Pramudya Nugraha
  2. `13524120` — Jonathan Alveraldo Bangun
  3. `13524024` — Billie Bhaskara Wibawa
  4. `13524075` — Hakam Avicena Mustain
  5. `13524030` — Irvin Tandiarrang Sumual

---

## 2. Nama Sistem dan Perusahaan
- **Nama Sistem**: Brocode Management System
- **Nama Perusahaan**: Brocode Barbershop

---

## 3. Deskripsi Sistem

**Brocode Management System** adalah sistem informasi terintegrasi berbasis **Odoo 18.0 ERP** yang dirancang khusus untuk mendigitalisasi dan mengintegrasikan seluruh proses bisnis multi-cabang **Brocode Barbershop** (Cabang Jatinangor, Dipatiukur, dan Dago Pakar). Sistem ini menggantikan pencatatan manual yang sebelumnya terfragmentasi dengan satu platform terpusat yang menghubungkan operasional layanan pelanggan di garda depan (*front office*) dengan fungsi manajemen SDM, pengadaan perlengkapan, keuangan, tata kelola rapat, hingga pelaporan eksekutif di kantor pusat (*head office*).

Secara fungsional, sistem ini mengimplementasikan seluruh kebutuhan fungsional (**FR-01 hingga FR-19**) yang mencakup: portal reservasi *self-service* pelanggan di `/portal` dengan mekanisme penguncian slot waktu otomatis (*anti-double-booking*), pengelolaan *reschedule* dan pembatalan beserta alasan wajib, pencatatan profil serta preferensi gaya rambut pelanggan, penjadwalan shift kapster dengan pemindaian dampak ketidakhadiran (*impact scan*) dan pemantauan kuota minimum kapster harian, siklus pengadaan (*purchase order*) berbatas *cut-off* dengan persetujuan berjenjang, pengajuan biaya & *reimbursement* dengan validasi plafon *petty cash*, *checklist* kesiapan buka-tutup toko (*opening/closing* & deteksi lembur), dokumentasi notulen rapat yang bersifat *immutable* beserta pelacakan *action item*, dasbor operasional serta laporan kinerja bisnis dan keuangan eksekutif (PDF), hingga *audit trail* transaksi yang tidak dapat dimodifikasi.

Untuk menjamin keamanan dan keberlanjutan (*sustainability*) pada penggunaan nyata, sistem menerapkan kontrol akses berbasis peran (*Role-Based Access Control* / **RBAC**) untuk 7 peran pengguna dengan isolasi data per cabang (*record rules*) dan proteksi penguncian akun otomatis terhadap percobaan login gagal. Selain itu, seluruh parameter kebijakan operasional—seperti durasi kunci slot, batas jam pemesanan, batas *reschedule*, plafon *petty cash*, tanggal *cut-off* pengadaan, jam buka/tutup standar, hingga logo dan nama brand perusahaan—dapat dikonfigurasi secara dinamis melalui menu **Master Data → System Configuration** oleh General Manager atau Owner tanpa perlu mengubah kode sumber.

---

## 4. Cara Menjalankan Sistem

### Prasyarat
Pastikan perangkat telah terpasang:
- **Docker** & **Docker Compose** (Docker Desktop aktif)
- **Git**
- **Python 3.10+** *(opsional, untuk menjalankan suite pengujian otomatis)*

---

### Langkah 1: Clone Repositori & Siapkan Konfigurasi Environment
Clone repositori ini lalu salin berkas `.env.example` menjadi `.env` (nilai default sudah siap pakai untuk lingkungan lokal):

```bash
git clone <url-repositori-anda>
cd IF3141-odoo-K03-G03
cp .env.example .env
```

*(Di Windows PowerShell, gunakan `Copy-Item .env.example .env`.)*


---

### Langkah 2: Jalankan Container Database & Odoo 18
Jalankan seluruh layanan (`brocode_db` PostgreSQL 16 dan `brocode_web` Odoo 18) menggunakan Docker Compose:

```bash
docker compose up -d
```

Pantau proses inisialisasi modul `brocode_barbershop` hingga selesai (sekitar 45–60 detik pada dijalankan pertama kali):

```bash
docker compose logs -f web
```

---

### Langkah 3: Akses Portal Pelanggan (*Self-Service*)
Buka peramban (*browser*) dan akses halaman portal pelanggan:

```text
http://localhost:8069/portal
```

**Expected Result:**
- Halaman **Brocode Barbershop Customer Portal** tampil dengan logo resmi Brocode, kontras warna yang jelas, dan 4 tab utama yang berfungsi penuh:
  1. **Pesan Jadwal** (pilih cabang, layanan, tanggal, kapster, kunci slot 5 menit, dan konfirmasi booking)
  2. **Cek / Reschedule / Batal** (cari booking dengan kode & nomor WhatsApp, ubah jadwal, atau batalkan dengan alasan)
  3. **Profil & Preferensi** (lihat riwayat kunjungan & simpan kapster favorit serta catatan gaya rambut)
  4. **Status Gerai** (lihat status buka/tutup cabang, kuota kapster hari ini, serta tombol *Pesan di Cabang Ini*)


---

### Langkah 4: Login ke Backend ERP Odoo
Klik tombol **Login Staff** di pojok kanan atas `/portal` atau akses langsung:

```text
http://localhost:8069/web/login
```

Masukkan kredensial sesuai peran pada **Bagian 5** (misalnya `gm@brocode.id` / `brocode123` untuk akses penuh manajemen operasional), lalu klik **Log in**.

**Expected Result:**
- Halaman login menampilkan logo resmi **Brocode Barbershop**.
- Setelah login berhasil, pengguna masuk ke ruang kerja Odoo dan dapat membuka aplikasi **Brocode Barbershop** dengan menu operasional, master data, pelaporan eksekutif, serta *audit trail* sesuai hak akses (*RBAC*) masing-masing peran.

---

### Langkah 5: Menjalankan Pengujian Otomatis *(Opsional / Verifikasi)*
Untuk memverifikasi seluruh logika domain (Unit, Integration, dan End-to-End Tests) secara otomatis:

```bash
python scripts/run_tests.py
```

**Expected Result:**
- Seluruh **64 pengujian otomatis** (47 Unit Tests, 11 Integration Tests, dan 6 End-to-End Tests) berstatus **`PASSED`** dengan *exit code* `0`.

---

## 5. Kredensial Tiap Role

Seluruh akun berikut telah di-*seed* secara otomatis saat modul `brocode_barbershop` diinstal dan dapat langsung digunakan oleh Asisten di **`http://localhost:8069/web/login`** (serta `/portal` untuk pelanggan):

| Role | Nama Pengguna | Username / Login | Password | Cakupan Cabang | Keterangan / Skenario Uji Utama |
|---|---|---|---|---|---|
| **Owner** | Ahmad Fauzi | `owner@brocode.id` | `brocode123` | Semua Cabang (HQ) | Akses tertinggi: memantau dasbor lintas cabang, mencetak Laporan Kinerja Bisnis & Keuangan Eksekutif (PDF), menelusuri *Audit Trail*, serta mengelola *System Configuration* & hak akses pengguna. |
| **General Manager** | Hendra Wijaya | `gm@brocode.id` | `brocode123` | Semua Cabang (HQ) | Menyetujui/menolak *Purchase Order* (FR-09), memverifikasi notulen rapat & *action item* (FR-14/15), mencetak laporan eksekutif (FR-17), mengelola akun/buka blokir user (FR-18), *audit trail* (FR-19), dan mengatur *System Configuration*. |
| **Manager of HR** | Bambang Soedirgo | `hr@brocode.id` | `brocode123` | Semua Cabang (HQ) | Mengelola profil & jadwal shift kapster lintas cabang (FR-05), menindaklanjuti dampak absensi kapster (FR-06), serta memantau peringatan kuota minimum kapster harian (FR-07). |
| **Finance** | Citra Dewi | `finance@brocode.id` | `brocode123` | Semua Cabang (HQ) | Mengaudit pengajuan biaya & *reimbursement* (FR-10/11), meminta revisi, menyetujui serta mencairkan dana (*reimburse*), dan menelusuri *Audit Trail* keuangan. |
| **Cashier / Front Office** | Rian Hidayat *(Jatinangor)*<br>Rina *(Dipatiukur)*<br>Head Cashier *(Dago Pakar)* | `cashier.jtg@brocode.id`<br>`cashier.du@brocode.id`<br>`cashier.dgp@brocode.id` | `brocode123` | Terisolasi per Cabang | Mengelola reservasi cabang (*Check-In / InService / Completed / No-Show*), mengajukan *Purchase Order* perlengkapan (FR-08), mengajukan klaim biaya/*petty cash* (FR-10), serta mengisi *Checklist Opening & Closing* toko (FR-12/13). |
| **Barber / Kapster** | Ahmad Fadillah *(Jatinangor)*<br>Eko Prasetyo *(Dipatiukur)*<br>Ian Gunawan *(Dago Pakar)* | `barber.ahmad@brocode.id`<br>`barber.eko@brocode.id`<br>`barber.ian@brocode.id` | `brocode123` | Terisolasi per Cabang | Melihat jadwal layanan dan reservasi pribadinya, memperbarui status shift (*On Leave / Off Duty*) untuk memicu *impact scan* reservasi terdampak (FR-06), serta melihat preferensi gaya rambut pelanggan. |
| **Customer / Pelanggan** | Rizky Pratama | `pelanggan@brocode.id`<br>*(atau publik di `/portal` dengan No. WA `081234567890`)* | `brocode123`<br>*(tanpa login di `/portal`)* | Semua Cabang (Publik) | Melakukan pemesanan slot layanan mandiri (FR-01), *reschedule* & pembatalan dengan alasan (FR-02/03), serta memperbarui preferensi gaya rambut & kapster favorit (FR-04). |

---

## 6. Kesimpulan dan Saran

### Kesimpulan
Pengembangan **Brocode Management System** berbasis Odoo 18.0 berhasil mewujudkan sistem informasi perusahaan yang terpadu bagi operasional multi-cabang Brocode Barbershop. Seluruh 19 kebutuhan fungsional (mulai dari reservasi pelanggan mandiri, manajemen jadwal dan kuota kapster, pengadaan perlengkapan, klaim biaya dan *reimbursement*, *checklist* kesiapan gerai, dokumentasi rapat, hingga pelaporan eksekutif dan *audit trail* permanen) telah terimplementasi dengan pemisahan hak akses (*RBAC*) yang ketat dan terverifikasi melalui 64 kasus uji otomatis. Selain itu, penyediaan modul *System Configuration* memastikan aturan bisnis dan identitas merek perusahaan dapat disesuaikan secara fleksibel seiring perkembangan operasional di masa depan.

### Saran
Untuk pengembangan pada tahap selanjutnya, sistem dapat ditingkatkan dengan menambahkan fitur *auto-generate* jadwal shift kapster secara berkala (mingguan/bulanan) agar kepala kapster atau HR cukup melakukan penyesuaian berbasis pengecualian (*management by exception*) saat terdapat izin atau perubahan shift. Selain itu, integrasi langsung dengan *WhatsApp Business API* untuk pengiriman pengingat reservasi otomatis dan integrasi *payment gateway* (QRIS/Virtual Account) pada portal pelanggan akan semakin meningkatkan pengalaman pelanggan sekaligus mempercepat rekonsiliasi keuangan cabang.

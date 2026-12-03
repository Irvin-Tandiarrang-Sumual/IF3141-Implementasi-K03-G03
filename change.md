# Laporan Audit Konsistensi & Kesesuaian Dokumen Milestone 5 (`change.md`)

Dokumen ini berisi daftar ketidakkonsistenan internal pada **`Milestone5.docx`** serta ketidaksesuaian antara narasi/tabel di **`Milestone5.docx`** dengan **implementasi sistem aktual** (`custom_addons/brocode_barbershop`) dan dokumen **Milestone 3 & 4**.

> **Catatan:** Sesuai arahan, seluruh rekomendasi perubahan di bawah ini **berfokus pada perbaikan dokumen `Milestone5.docx`** (bukan mengubah codebase).

---

## Ringkasan Temuan Utama

1. **Kelengkapan & Kebersihan Dokumen (`Milestone5.docx`)**:
   - Masih terdapat **teks instruksi template** yang belum dihapus pada subbab *Fitur* dan *Cara Penggunaan*.
   - Subbab **Cara Penggunaan** belum selesai diisi (baru ada `F-01` dengan teks placeholder dan `F-02` kosong `…`).
   - **Tabel 1.1** dan **Tabel 1.2** masih menyisakan baris contoh template **`F-1 | Payment`** yang bukan bagian dari sistem.
   - Dari 33 gambar fitur (`Gambar 1.1`–`Gambar 1.33`), hanya terdapat **2 file gambar** di dalam `.docx`, dan seluruh caption `Gambar 1.2`–`Gambar 1.33` masih tertulis **`"Fitur Login"`**.
2. **Ketidaksesuaian dengan Implementasi Aktual**:
   - Beberapa detail teknis di narasi tidak sesuai dengan kode (misal: kuota reschedule tertulis `2x` padahal `1x`; status `In Progress` padahal `InService`; status `To Do -> In Progress -> Done` padahal `Assigned -> InProgress -> UnderReview -> Done`; hash `bcrypt` padahal `PBKDF2`; `F-03` lockout otomatis & `F-04` redirect per peran belum aktif di login Odoo).
   - Fitur yang sudah diimplementasikan (seperti **Portal Pelanggan `/portal`**, **Operational Branch Dashboard Kanban**, **Ekspor Excel `.xlsx` Laporan Eksekutif**, **PDF PO & Risalah Rapat**, **System Configuration**, dan **REST API**) belum terdokumentasi di `Milestone5.docx`.

---

## Bagian 1: Ketidakkonsistenan Internal & Sisa Template pada `Milestone5.docx`

| No | Lokasi di `Milestone5.docx` | Masalah / Ketidakkonsistenan | Yang Harus Diubah pada Dokumen |
|---|---|---|---|
| 1 | Subbab `## Fitur` (awal subbab) | Masih tertinggal teks instruksi soal: *"Jelaskan per poin fitur apa saja yang tersedia... menggunakan penomoran I.1.1, I.1.2..."*. | **Hapus** paragraf instruksi tersebut, dan sesuaikan penomoran sub-subbab menjadi `I.1.1`, `I.1.2`, dst. jika diwajibkan format penomoran tersebut. |
| 2 | Caption `Gambar 1.2` s.d. `Gambar 1.33` & jumlah gambar | Semua caption dari `Gambar 1.2` sampai `Gambar 1.33` masih tertulis **"Fitur Login"**, dan di dalam `.docx` hanya ada 2 media gambar. | **Ganti caption** setiap gambar sesuai nama fiturnya masing-masing dan **masukkan tangkapan layar asli** dari aplikasi untuk seluruh 33+ fitur. |
| 3 | Subbab `## Cara Penggunaan` | Masih tertinggal teks instruksi template (*"Jelaskan per poin cara penggunaan..."*). Baru berisi `Fitur 1 : login (F-01)` (langkahnya menyebut tombol *"Masuk"* di pojok kanan atas halaman utama, padahal halaman login Odoo `/web/login` langsung menampilkan form Email & Password) dan `Fitur 2 : <nama fitur> (F-02) …`. | **Hapus** instruksi template, perbaiki langkah `F-01` sesuai tampilan `/web/login` (atau `/portal` → tombol *Login Staff / Odoo*), dan **lengkapi cara penggunaan + screenshot beranotasi** untuk seluruh fitur (`F-02` s.d. fitur terakhir). |
| 4 | Penomoran Gambar di `Cara Penggunaan` | Tertulis `Gambar 1.2 Cara Penggunaan Fitur Login`, bentrok/duplikat dengan `Gambar 1.2` pada subbab `Fitur`. | Gunakan penomoran gambar yang berurutan (melanjutkan nomor terakhir dari subbab Fitur, misal `Gambar 1.34`, `1.35`, dst.) atau format per subbab (`Gambar I.2.1`, dst.). |
| 5 | `Tabel 1.1` & `Tabel 1.2` (baris pertama) | Masih ada baris contoh template: `F-1 | Payment | FR-1 | Sistem dapat menangani transaksi dan pembayaran` (Tabel 1.1) dan `F-1 | Payment | Melakukan Pembayaran` (Tabel 1.2). Sistem kasir MOKA berada di luar ruang lingkup Odoo (Milestone 3). | **Hapus** baris `F-1 | Payment` pada Tabel 1.1 dan Tabel 1.2. |
| 6 | `Tabel 1.2` (Kolom Use Case) | Nama Use Case pada Tabel 1.2 tidak merujuk pada ID resmi `UC-01`–`UC-13` dari Milestone 4 dan memecahnya menjadi 33 nama ad-hoc (termasuk `Unlock Account` yang tidak ada sebagai UC tersendiri di Milestone 4). | Tambahkan referensi kode `UC-XX` dari Milestone 4 di samping deskripsi skenario pada Tabel 1.2 agar *traceability* ke Milestone 4 konsisten. |

---

## Bagian 2: Ketidaksesuaian Narasi Fitur dengan Implementasi Sistem Aktual

### 1. Fitur Autentikasi, RBAC & Navigasi (`F-01`–`F-06`)
- **`F-01` (User Login)**:
  - *Tertulis:* Memverifikasi kredensial terhadap hash terenkripsi **`bcrypt`**.
  - *Aktual:* Odoo 18 secara default menggunakan hashing **`PBKDF2-SHA512`** (`passlib`), bukan `bcrypt`.
  - *Perubahan Dokumen:* Ubah penyebutan `bcrypt` menjadi `PBKDF2-SHA512` (standar keamanan Odoo 18).
- **`F-03` (Account Lockout Protection)**:
  - *Tertulis:* Sistem secara otomatis menghitung kegagalan login dari formulir login dan mengunci akun (`is_locked = True`) selama 15 menit setelah 5x gagal berturut-turut.
  - *Aktual:* Field & method lockout (`increment_failed_attempts`, `lock_account`, `unlock_account`) sudah ada di `models/system_user.py` dan tombol *Unlock Account* ada di form user, **namun** belum dihubungkan ke event gagal login `/web/login` Odoo (karena ditandai tidak dibutuhkan pada P0).
  - *Perubahan Dokumen:* Jelaskan bahwa mekanisme lockout tersedia sebagai modul kebijakan/administrasi akun (`is_locked`, `lock_until`, tombol *Unlock Account* oleh GM) atau hapus klaim bahwa form `/web/login` otomatis mengunci setelah 5x salah input.
- **`F-04` (Role-Based Home Action Redirection)**:
  - *Tertulis:* Setelah login, Kasir diarahkan ke menu Reservasi, sedangkan GM diarahkan ke Dasbor Operasional.
  - *Aktual:* Pada `__init__.py` (`_post_init_hook`), seluruh user `@brocode.id` diberi `action_id` default yang sama (`brocode_reservation_action`).
  - *Perubahan Dokumen:* Sesuaikan narasi bahwa secara default akun diarahkan ke modul *Reservations* (dan dapat disesuaikan per pengguna melalui field `Home Action` di pengaturan user).
- **`F-05` (Role-Based Access Control)**:
  - *Tertulis:* Menyebut 9 tingkatan peran: `Owner, General Manager, HR Manager, Finance, Head of Cashier, Head of Barbershop, Barber, Office Boy, dan Customer`.
  - *Aktual (`security/security_groups.xml`):* 9 grup keamanan (`res.groups`) yang terimplementasi adalah `Customer`, `Office Boy`, `Barber`, `Cashier / Front Office`, `Head of Cashier`, `Manager of HR`, `Finance`, `General Manager`, dan `Owner` (tidak ada grup `res.groups` terpisah bernama `Head of Barbershop`, melainkan `Cashier / Front Office`).
  - *Perubahan Dokumen:* Sesuaikan daftar 9 peran pada `F-05` dan `Tabel 1.1` agar sama persis dengan `security_groups.xml`.

### 2. Fitur Reservasi & Pelanggan (`F-07`–`F-13`)
- **`F-07` (Haircut Service Booking)**:
  - *Tambahan Aktual:* Implementasi juga mencakup penguncian slot **5 menit** (`Locked` dengan `locked_at`), validasi irisan durasi layanan (`service_time` s.d. `service_end_time`), validasi kapasitas kursi cabang (`seating_capacity`), batas maksimal **14 hari ke depan**, auto-`NoShow` (> 15 menit terlambat via cron), serta **Portal Pelanggan Self-Service (`/portal`)**.
  - *Perubahan Dokumen:* Lengkapi narasi `F-07` dengan detail aturan tersebut.
- **`F-08` (Reservation Reschedule)**:
  - *Tertulis:* Kuota maksimal **`2 kali reschedule`** dan status akhir **`Rescheduled`**.
  - *Aktual (`models/reservation.py`, `models/system_config.py`):* Batas default adalah **maksimal `1 kali` reschedule** (`max_reschedule_allowed = 1`), dan setelah reschedule berhasil status kembali menjadi **`Confirmed`** (serta tersedia wizard *Reschedule / Re-assign* di backend).
  - *Perubahan Dokumen:* Ubah `2 kali` menjadi `1 kali (dapat dikonfigurasi di System Configuration)` dan status akhir menjadi `Confirmed`.
- **`F-10` (Customer Check-in & Service Completion)**:
  - *Tertulis:* Status berubah dari `Confirmed` ke **`In Progress`**, lalu `Completed`.
  - *Aktual:* Nama status di sistem adalah **`In Service`** (`InService`).
  - *Perubahan Dokumen:* Ubah `In Progress` menjadi `In Service` (`InService`).
- **`F-11` (Customer Profile Management)**:
  - *Tertulis:* Validasi format nomor telepon minimal 10 digit diawali `08` atau `+62`.
  - *Aktual (`models/customer.py`):* Regex memvalidasi **`08` atau `628` dengan panjang 10–14 digit** (tanda `+`, spasi, dan `-` dibersihkan sebelum validasi, sehingga wajib diawali `08` atau `628`).
  - *Perubahan Dokumen:* Perbaiki keterangan format menjadi `10–14 digit angka diawali 08 atau 628`.
- **`F-13` (Customer Visit & Transaction History)**:
  - *Tertulis:* Merekapitulasi nominal belanja & menampilkan ringkasan total pengeluaran pada profil pelanggan.
  - *Aktual (`models/customer.py`, `views/customer_views.xml`):* Sistem menampilkan `total_visits` dan daftar riwayat reservasi (`reservation_ids`) beserta `total_price` tiap kunjungan, tetapi **belum memiliki field total akumulasi pengeluaran** (`total_spent`) pada form profil pelanggan.
  - *Perubahan Dokumen:* Ubah narasi keluaran menjadi *"daftar kronologis riwayat reservasi beserta tarif tiap kunjungan dan akumulasi total kunjungan (`total_visits`)"*.

### 3. Fitur Jadwal Kapster & Kesiapan Gerai (`F-14`–`F-19`)
- **`F-15` (Barber Leave Request & Approval)**:
  - *Tertulis:* Melalui alur persetujuan berjenjang oleh `Head of Barbershop` atau `Manager of HR`.
  - *Aktual (`models/barber_schedule.py`):* Tidak ada status *Pending Approval* maupun peran `Head of Barbershop` di grup keamanan; pelaporan sakit/cuti (`action_mark_on_leave`) mewajibkan `absence_reason` dan unggahan bukti (`absence_proof`), menolak tanggal masa lampau, dan langsung mengubah status menjadi `on_leave` serta memicu pemindaian reservasi terdampak (`FR-06`).
  - *Perubahan Dokumen:* Sesuaikan narasi `F-15` agar mencerminkan validasi wajib alasan + dokumen bukti, penolakan tanggal lampau, dan perubahan status langsung ke `On Leave`.
- **`F-18` & `F-19` (Store Opening & Closing Readiness)**:
  - *Aktual (`models/store_readiness.py`):* Selain kebersihan, sterilisasi, dan modal kasir, checklist juga mencakup **AC/lampu/audio** (`checklist_ac_lights`), **handuk & apron bersih** (`checklist_towels`), **rekonsiliasi kas & POS** (`checklist_pos_reconciled`), **catatan kendala fasilitas** (`facility_notes`), serta badge ketepatan waktu buka (**`OnTime <= 10:00 WIB` / `LateOpening`**).
  - *Perubahan Dokumen:* Tambahkan item-item tersebut pada narasi `F-18`, `F-19`, dan `Tabel 1.1`.

### 4. Fitur Pengadaan & Klaim Kas Kecil (`F-20`–`F-26`)
- **`F-20` (Inventory Catalog)**:
  - *Pemetaan `Tabel 1.1`:* Dipetakan ke `FR-10`. Sebaiknya juga mencatat kaitannya dengan `FR-08` & `FR-16`.
- **`F-24` (Petty Cash Claim Submission)**:
  - *Aktual (`models/expense.py`):* Sistem juga memvalidasi tipe berkas bukti (**hanya `JPG`, `PNG`, `PDF` maksimal `5 MB`**, menolak file executable) dan menandai peringatan jika nominal melebihi plafon *petty cash* (`petty_cash_max_limit`, default Rp2.000.000).
  - *Perubahan Dokumen:* Tambahkan detail validasi format/ukuran file dan soft-limit plafon kas kecil pada `F-24`.
- **`F-25` & `F-26` (Audit & Reimbursement)**:
  - *Tertulis:* Status **`Revision`** (`F-25`) dan pengesahan **`Audited`** (`F-26`).
  - *Aktual (`models/expense.py`):* Status yang digunakan adalah `ExpenseDraft` → `Submitted` → `UnderAudit` → **`RevisionNeeded`** / **`Approved`** → `Reimbursed`. Saat `Reimbursed`, sistem juga mengecek dan memotong **`petty_cash_balance`** cabang secara otomatis serta menyimpan **`transfer_proof`** dan **`reimbursed_at`**.
  - *Perubahan Dokumen:* Perbaiki nama status (`RevisionNeeded`, `UnderAudit`, `Approved`, `Reimbursed`) serta tambahkan mekanisme pengecekan/pemotongan saldo kas kecil cabang dan unggah bukti transfer pada `F-26`.

### 5. Fitur Rapat, Dasbor, Pelaporan & Audit Trail (`F-27`–`F-33`)
- **`F-27` (Meeting Minutes Recording)**:
  - *Aktual (`models/meeting.py`):* Memiliki kode unik (`AGD-YYYYMM-XXX`), `location`, `chaired_by`, `locked_at`, status `draft → scheduled → in_progress → completed`, validasi tanggal rapat tidak boleh di masa lampau saat dijadwalkan, cron peringatan SLA 24 jam, dan **ekspor PDF Risalah Rapat Resmi**.
  - *Perubahan Dokumen:* Lengkapi narasi `F-27` dengan atribut, status `In Progress`, SLA 24 jam, dan cetakan PDF risalah rapat.
- **`F-29` (Action Items Kanban & Overdue)**:
  - *Tertulis:* Siklus kerja **`To Do -> In Progress -> Done`**.
  - *Aktual (`models/meeting.py`):* Siklus status sebenarnya adalah **`Assigned -> InProgress -> UnderReview -> Done`** (dan **`Overdue`**), dilengkapi prioritas (`low/medium/high`), `progress_percent`, unggahan bukti dokumen (`PDF/XLSX/Image`), `evaluation_notes`, dan pengingat H-1 deadline.
  - *Perubahan Dokumen:* Ubah siklus status menjadi `Assigned -> InProgress -> UnderReview -> Done` (+ `Overdue`).
- **`F-30` (Dashboard Analitik Kinerja Operasional Multi-Gerai)**:
  - *Tertulis:* Hanya menyebut pivot table dan diagram grafis.
  - *Aktual:* Selain Graph/Pivot Analytics, sistem memiliki **Operational Branch Dashboard** (Kanban real-time 4 widget: *Chair Occupancy %*, *Today's Bookings*, *Store Readiness*, *Active Barbers* + banner peringatan *Understaffed* & *Low Stock*).
  - *Perubahan Dokumen:* Tambahkan deskripsi Operational Branch Dashboard terpadu tersebut pada `F-30`.
- **`F-31` (Laporan Eksekutif)**:
  - *Tertulis:* Hanya menyebut pembuatan dokumen **PDF**.
  - *Aktual:* Melalui wizard **Executive Report (`FR-17`)**, pimpinan dapat mengekspor laporan kinerja terpusat dalam format **PDF dan Excel (`.xlsx`)**, mencakup *branch breakdown*, *readiness compliance rate*, dan *action items completion rate*. Selain itu, tersedia juga cetak PDF untuk **Official Purchase Order (`FR-09`)** dan **Official Meeting Minutes (`FR-14`)**.
  - *Perubahan Dokumen:* Perbarui `F-31` agar mencakup ekspor **PDF & Excel (`.xlsx`)**, atau tambahkan poin fitur terpisah untuk ekspor Excel & cetakan PDF PO/Notulen.
- **`F-33` (Audit Trail Inspection & Filtering)**:
  - *Tertulis:* Hak akses khusus untuk **General Manager dan Owner**.
  - *Aktual:* Peran **`Finance`** juga memiliki hak baca terhadap `Audit Trail & Compliance` (`security/ir.model.access.csv` dan `views/menus.xml`). Selain itu, `F-32`/`F-33` juga mencatat `ip_address`, `old_value`, dan `new_value`.
  - *Perubahan Dokumen:* Tambahkan peran `Finance` pada pihak yang berhak meninjau Audit Trail dan sebutkan pencatatan `ip_address`, `old_value`, dan `new_value`.

---

## Bagian 3: Fitur Implementasi yang Belum Tercantum di `Milestone5.docx`

Fitur-fitur berikut sudah ada di sistem (`custom_addons/brocode_barbershop`) dan sebaiknya ditambahkan ke subbab **Fitur** (`F-34` dst.), **Cara Penggunaan**, **Tabel 1.1**, dan **Tabel 1.2**:

1. **Portal Pelanggan Self-Service (`/portal`)** (`controllers/portal.py`): Antarmuka web publik responsif untuk pemesanan slot dengan kunci sementara 5 menit, pelacakan/reschedule/pembatalan mandiri, pengelolaan profil & preferensi pelanggan terverifikasi kode booking, serta pemantauan status kesiapan & kuota kapster cabang secara langsung.
2. **Konfigurasi Kebijakan Sistem Dinamis (`System Configuration`)** (`models/system_config.py`): Pengelolaan parameter operasional (nama & logo brand, pengumuman portal, durasi lock slot, batas advance booking, batas reschedule, kapasitas default, jam buka/tutup/lembur, plafon petty cash) melalui UI tanpa mengubah kode.
3. **Cetak Dokumen Resmi Purchase Order (PDF) & Risalah Rapat (PDF)** (`report/executive_report_views.xml`).
4. **REST API Terintegrasi (`/api/v1/...`)** (`controllers/*.py`): Endpoint JSON terproteksi untuk katalog, reservasi, pelanggan, pengadaan, pengeluaran, dan status kesiapan gerai.

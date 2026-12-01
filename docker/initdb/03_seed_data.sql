INSERT INTO brocode_branch (id, name, code, address, phone_number, seating_capacity, min_barber_quota, operating_hours, petty_cash_balance, is_active)
VALUES
(1, 'Cabang Dipatiukur', 'BR-DU', 'Jl. Dipati Ukur No. 88, Lebakgede, Coblong, Kota Bandung', '081122334455', 4, 4, '10:00 - 21:00 WIB', 1315000.00, true),
(2, 'Cabang Jatinangor', 'BR-JTG', 'Jl. Raya Jatinangor No. 120, Sumedang, Jawa Barat', '081122334456', 4, 4, '10:00 - 21:00 WIB', 1500000.00, true),
(3, 'Cabang Dago Pakar', 'BR-DGP', 'Jl. Dago Pakar Permai No. 45, Cimenyan, Kabupaten Bandung', '081122334457', 4, 4, '10:00 - 21:00 WIB', 1500000.00, true)
ON CONFLICT (code) DO UPDATE SET
    name = EXCLUDED.name,
    address = EXCLUDED.address,
    phone_number = EXCLUDED.phone_number,
    seating_capacity = EXCLUDED.seating_capacity,
    min_barber_quota = EXCLUDED.min_barber_quota,
    operating_hours = EXCLUDED.operating_hours,
    petty_cash_balance = EXCLUDED.petty_cash_balance,
    is_active = EXCLUDED.is_active;

INSERT INTO res_users (id, user_code, name, login, password, email, role, branch_id, failed_login_attempts, is_locked, lock_until, active)
VALUES
(1, 'USR-CSH-01', 'Rina (Kasir Dipatiukur)', 'rina.cashier@brocode.id', 'brocode123', 'rina.cashier@brocode.id', 'head_cashier', 1, 0, false, NULL, true),
(2, 'USR-CSH-02', 'Rian Hidayat', 'rian.hidayat@brocode.id', 'brocode123', 'rian.hidayat@brocode.id', 'head_cashier', 2, 0, false, NULL, true),
(3, 'USR-GM-01', 'Hendra Wijaya (General Manager)', 'hendra.gm@brocode.id', 'brocode123', 'hendra.gm@brocode.id', 'general_manager', NULL, 0, false, NULL, true),
(4, 'USR-HR-01', 'Bambang Soedirgo (Manager HR)', 'bambang.hr@brocode.id', 'brocode123', 'bambang.hr@brocode.id', 'hr_manager', NULL, 0, false, NULL, true),
(5, 'USR-FIN-01', 'Citra Dewi (Finance Officer)', 'citra.finance@brocode.id', 'brocode123', 'citra.finance@brocode.id', 'finance', NULL, 0, false, NULL, true),
(6, 'USR-OWN-01', 'Ahmad Fauzi (Owner)', 'ahmad.fauzi@brocode.id', 'brocode123', 'ahmad.fauzi@brocode.id', 'owner', NULL, 0, false, NULL, true),
(7, 'USR-BBR-01', 'Budi Santoso', 'budi.santoso@brocode.id', 'brocode123', 'budi.santoso@brocode.id', 'barber', 1, 0, false, NULL, true),
(8, 'USR-BBR-02', 'Agus Setiawan', 'agus.setiawan@brocode.id', 'brocode123', 'agus.setiawan@brocode.id', 'barber', 1, 0, false, NULL, true),
(9, 'USR-BBR-03', 'Dedi Kurniawan', 'dedi.kurniawan@brocode.id', 'brocode123', 'dedi.kurniawan@brocode.id', 'barber', 1, 0, false, NULL, true),
(10, 'USR-BBR-04', 'Fajar Pratama', 'fajar.pratama@brocode.id', 'brocode123', 'fajar.pratama@brocode.id', 'barber', 1, 0, false, NULL, true),
(11, 'USR-BBR-05', 'Eko Prasetyo', 'eko.prasetyo@brocode.id', 'brocode123', 'eko.prasetyo@brocode.id', 'barber', 2, 0, false, NULL, true),
(12, 'USR-CSH-DU', 'Head Cashier Dipatiukur (Alias)', 'cashier.du@brocode.id', 'brocode123', 'rina.cashier@brocode.id', 'head_cashier', 1, 0, false, NULL, true),
(13, 'USR-CSH-JTG', 'Head Cashier Jatinangor (Alias)', 'cashier.jtg@brocode.id', 'brocode123', 'rian.hidayat@brocode.id', 'head_cashier', 2, 0, false, NULL, true),
(14, 'USR-GM-ALIAS', 'General Manager (Alias)', 'gm@brocode.id', 'brocode123', 'hendra.gm@brocode.id', 'general_manager', NULL, 0, false, NULL, true),
(15, 'USR-HR-ALIAS', 'Manager HR (Alias)', 'hr@brocode.id', 'brocode123', 'bambang.hr@brocode.id', 'hr_manager', NULL, 0, false, NULL, true),
(16, 'USR-FIN-ALIAS', 'Finance Officer (Alias)', 'finance@brocode.id', 'brocode123', 'citra.finance@brocode.id', 'finance', NULL, 0, false, NULL, true),
(17, 'USR-OWN-ALIAS', 'Owner (Alias)', 'owner@brocode.id', 'brocode123', 'ahmad.fauzi@brocode.id', 'owner', NULL, 0, false, NULL, true),
(18, 'USR-CSH-01-U', 'Rina (Kasir Dipatiukur - Username)', 'rina_cashier', 'brocode123', 'rina.cashier@brocode.id', 'head_cashier', 1, 0, false, NULL, true)
ON CONFLICT (login) DO UPDATE SET
    user_code = EXCLUDED.user_code,
    name = EXCLUDED.name,
    password = EXCLUDED.password,
    email = EXCLUDED.email,
    role = EXCLUDED.role,
    branch_id = EXCLUDED.branch_id,
    failed_login_attempts = EXCLUDED.failed_login_attempts,
    is_locked = EXCLUDED.is_locked,
    lock_until = EXCLUDED.lock_until,
    active = EXCLUDED.active;

INSERT INTO brocode_barber (id, barber_code, user_id, name, branch_id, specialization, is_active)
VALUES
(1, 'BBR-01', 7, 'Budi Santoso', 1, 'Classic & Fade Cut', true),
(2, 'BBR-02', 8, 'Agus Setiawan', 1, 'Modern Fade & Crop', true),
(3, 'BBR-03', 9, 'Dedi Kurniawan', 1, 'Beard Sculpting & Trim', true),
(4, 'BBR-04', 10, 'Fajar Pratama', 1, 'Gentlemen Classic & Styling', true),
(5, 'BBR-05', 11, 'Eko Prasetyo', 2, 'Classic Cut', true)
ON CONFLICT (barber_code) DO UPDATE SET
    user_id = EXCLUDED.user_id,
    name = EXCLUDED.name,
    branch_id = EXCLUDED.branch_id,
    specialization = EXCLUDED.specialization,
    is_active = EXCLUDED.is_active;

INSERT INTO brocode_customer (id, customer_code, name, phone_number, email, preferred_barber_id, preferred_branch_id, style_preferences, total_visits)
VALUES
(1, 'CUST-001', 'Dimas Prasetyo', '081234567890', 'dimas.prasetyo@gmail.com', 1, 1, 'Low fade 0.5 mm, textured top, water-based pomade finish', 5),
(2, 'CUST-002', 'Eko Wicaksono', '081298765432', 'eko.wicaksono@gmail.com', 1, 1, 'Classic side part, matte clay pomade, clean neckline', 2),
(3, 'CUST-003', 'Farhan Maulana', '081311223344', 'farhan.maulana@gmail.com', 2, 1, 'French crop haircut, neat taper fade, cooling hair tonic', 3),
(4, 'CUST-004', 'Gilang Ramadhan', '081377889900', 'gilang.ramadhan@gmail.com', 3, 1, 'Beard trim & contour shaping, hot towel shave', 1),
(5, 'CUST-005', 'Rizky Pratama', '081255667788', 'rizky.pratama@gmail.com', 5, 2, 'Buzz cut taper, natural look without product', 4)
ON CONFLICT (customer_code) DO UPDATE SET
    name = EXCLUDED.name,
    phone_number = EXCLUDED.phone_number,
    email = EXCLUDED.email,
    preferred_barber_id = EXCLUDED.preferred_barber_id,
    preferred_branch_id = EXCLUDED.preferred_branch_id,
    style_preferences = EXCLUDED.style_preferences,
    total_visits = EXCLUDED.total_visits;

INSERT INTO brocode_service (id, name, description, duration_minutes, price, is_active)
VALUES
(1, 'Gentlemen Haircut & Wash', 'Layanan potong rambut presisi, keramas bersih, pijat kepala rileks, dan aplikasi pomade styling resmi Brocode.', 45, 50000.00, true),
(2, 'Hair Tonic Special Cooling', 'Aplikasi tonik herbal ginseng sensasi dingin menyegarkan dengan pijatan stimulasi sirkulasi kulit kepala.', 15, 15000.00, true),
(3, 'Hot Towel Shave', 'Cukur kumis dan jenggot tradisional menggunakan kompres handuk hangat dan silet steril berstandar higienis.', 30, 35000.00, true),
(4, 'Beard Grooming & Royal Treatment', 'Perawatan jenggot lengkap, pembentukan kontur presisi, hot towel, dan aplikasi beard oil eksklusif.', 30, 40000.00, true),
(5, 'Hair Coloring Classic Dark', 'Pewarnaan rambut warna natural hitam pekat atau cokelat gelap dengan deep conditioning treatment.', 60, 90000.00, true)
ON CONFLICT (id) DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    duration_minutes = EXCLUDED.duration_minutes,
    price = EXCLUDED.price,
    is_active = EXCLUDED.is_active;

INSERT INTO brocode_barber_schedule (id, barber_id, branch_id, schedule_date, start_time, end_time, availability_status, absence_reason, medical_proof_file)
VALUES
(1, 1, 1, '2024-10-25', 10.00, 18.00, 'available', NULL, NULL),
(2, 2, 1, '2024-10-25', 10.00, 18.00, 'available', NULL, NULL),
(3, 3, 1, '2024-10-25', 13.00, 21.00, 'available', NULL, NULL),
(4, 4, 1, '2024-10-25', 13.00, 21.00, 'available', NULL, NULL),
(5, 1, 1, '2024-10-26', 10.00, 18.00, 'sick_leave', 'Demam tinggi dan radang tenggorokan akut', 'surat_dokter_budi.pdf'),
(6, 2, 1, '2024-10-26', 10.00, 18.00, 'available', NULL, NULL),
(7, 3, 1, '2024-10-26', 13.00, 21.00, 'available', NULL, NULL),
(8, 4, 1, '2024-10-26', 13.00, 21.00, 'available', NULL, NULL),
(9, 5, 2, '2024-10-25', 10.00, 18.00, 'available', NULL, NULL),
(10, 5, 2, '2024-10-26', 10.00, 18.00, 'available', NULL, NULL)
ON CONFLICT (barber_id, schedule_date, start_time, end_time) DO UPDATE SET
    availability_status = EXCLUDED.availability_status,
    absence_reason = EXCLUDED.absence_reason,
    medical_proof_file = EXCLUDED.medical_proof_file;

INSERT INTO brocode_reservation (id, name, customer_id, branch_id, barber_id, service_id, service_time, total_price, reservation_status, cancellation_reason, reschedule_count, locked_at, is_impacted, impact_reason)
VALUES
(1, 'BC-20241025-0001', 1, 1, 1, 1, '2024-10-25 16:00:00', 65000.00, 'Confirmed', NULL, 1, '2024-10-25 10:30:00', false, NULL),
(2, 'BC-20241026-0002', 2, 1, 1, 1, '2024-10-26 10:00:00', 65000.00, 'Rescheduled', NULL, 1, NULL, true, 'Kapster Budi Santoso mengajukan izin sakit (surat_dokter_budi.pdf)'),
(3, 'BC-20241026-0005', 3, 1, 1, 1, '2024-10-26 13:00:00', 65000.00, 'Rescheduled', NULL, 1, NULL, true, 'Kapster Budi Santoso mengajukan izin sakit (surat_dokter_budi.pdf)'),
(4, 'BC-20241026-0008', 4, 1, 1, 1, '2024-10-26 15:00:00', 65000.00, 'Cancelled', 'Kapster Budi Santoso sakit dan pelanggan memilih membatalkan pesanan', 0, NULL, true, 'Kapster Budi Santoso mengajukan izin sakit (surat_dokter_budi.pdf)'),
(5, 'BC-20241025-0010', 5, 2, 5, 1, '2024-10-25 14:00:00', 50000.00, 'Confirmed', NULL, 0, NULL, false, NULL)
ON CONFLICT (name) DO UPDATE SET
    customer_id = EXCLUDED.customer_id,
    branch_id = EXCLUDED.branch_id,
    barber_id = EXCLUDED.barber_id,
    service_id = EXCLUDED.service_id,
    service_time = EXCLUDED.service_time,
    total_price = EXCLUDED.total_price,
    reservation_status = EXCLUDED.reservation_status,
    cancellation_reason = EXCLUDED.cancellation_reason,
    reschedule_count = EXCLUDED.reschedule_count,
    is_impacted = EXCLUDED.is_impacted,
    impact_reason = EXCLUDED.impact_reason;

INSERT INTO brocode_inventory_item (id, sku, name, category, branch_id, current_stock, minimum_threshold, unit_price, unit_of_measure)
VALUES
(1, 'INV-POM-01', 'Brocode Water-Based Pomade 100g', 'hair_care', 1, 45, 10, 75000.00, 'pcs'),
(2, 'INV-BLD-01', 'Stainless Steel Single Edge Razor Blades', 'shaving_tool', 1, 15, 5, 65000.00, 'box'),
(3, 'INV-SHP-01', 'Anti-Dandruff Professional Shampoo 1L', 'hair_care', 1, 20, 5, 85000.00, 'bottle'),
(4, 'INV-TON-01', 'Cooling Menthol Hair Tonic 250ml', 'hair_care', 1, 30, 5, 50000.00, 'bottle'),
(5, 'INV-DIS-01', 'Disinfectant Spray & Sterilizer Fluid 500ml', 'sanitation', 1, 25, 5, 40000.00, 'bottle'),
(6, 'INV-NCK-01', 'Barber Disposable Neck Paper (5 Rolls)', 'store_supply', 1, 50, 20, 15000.00, 'roll')
ON CONFLICT (sku) DO UPDATE SET
    name = EXCLUDED.name,
    category = EXCLUDED.category,
    branch_id = EXCLUDED.branch_id,
    current_stock = EXCLUDED.current_stock,
    minimum_threshold = EXCLUDED.minimum_threshold,
    unit_price = EXCLUDED.unit_price,
    unit_of_measure = EXCLUDED.unit_of_measure;

INSERT INTO brocode_procurement_po (id, name, branch_id, vendor_id, vendor_name, month_period, total_budget, po_status, is_urgent, submission_date, rejection_reason, goods_receipt_number)
VALUES
(1, 'PO-202410-001', 1, 'VND-001', 'PT Barbershop Indo Supplies', '2024-10', 3210000.00, 'Received', false, '2024-10-20', NULL, 'GR-202410-001'),
(2, 'REQ-202410-002', 1, 'VND-001', 'PT Barbershop Indo Supplies', '2024-10', 7500000.00, 'Rejected', false, '2024-10-21', 'Pengajuan melebihi pagu anggaran bulanan cabang (maksimal Rp 5.000.000 per bulan)', NULL),
(3, 'PO-202410-003', 2, 'VND-002', 'CV Sumber Barbershop Jaya', '2024-10', 1250000.00, 'Approved', false, '2024-10-22', NULL, NULL)
ON CONFLICT (name) DO UPDATE SET
    branch_id = EXCLUDED.branch_id,
    vendor_id = EXCLUDED.vendor_id,
    vendor_name = EXCLUDED.vendor_name,
    month_period = EXCLUDED.month_period,
    total_budget = EXCLUDED.total_budget,
    po_status = EXCLUDED.po_status,
    is_urgent = EXCLUDED.is_urgent,
    submission_date = EXCLUDED.submission_date,
    rejection_reason = EXCLUDED.rejection_reason,
    goods_receipt_number = EXCLUDED.goods_receipt_number;

INSERT INTO brocode_procurement_line (id, po_id, inventory_item_id, item_name, quantity, unit_price, received_quantity)
VALUES
(1, 1, 1, 'Brocode Pomade Waterbased 100g', 30, 45000.00, 30),
(2, 1, 2, 'Pisau Silet Platinum Double Edge', 20, 25000.00, 20),
(3, 1, 3, 'Shampoo Anti-Dandruff Menthol 1L', 12, 65000.00, 12),
(4, 1, 4, 'Hair Tonic Herbal Ginseng 250ml', 16, 36250.00, 16),
(5, 2, 1, 'Brocode Pomade Waterbased 100g', 100, 45000.00, 0),
(6, 2, 3, 'Shampoo Anti-Dandruff Menthol 1L', 40, 75000.00, 0),
(7, 3, 5, 'Disinfectant Spray Sterilizer 500ml', 25, 40000.00, 0),
(8, 3, 6, 'Kertas Leher Higienis Disposable (Roll)', 16, 15625.00, 0)
ON CONFLICT (id) DO UPDATE SET
    po_id = EXCLUDED.po_id,
    inventory_item_id = EXCLUDED.inventory_item_id,
    item_name = EXCLUDED.item_name,
    quantity = EXCLUDED.quantity,
    unit_price = EXCLUDED.unit_price,
    received_quantity = EXCLUDED.received_quantity;

INSERT INTO brocode_expense_claim (id, name, branch_id, submitted_by_id, category, description, amount, receipt_filename, claim_status, audit_notes, revision_notes, reimbursed_at)
VALUES
(1, 'EXP-202410-001', 1, 1, 'Operasional Toko', 'Pembelian bohlam lampu LED dan sabun cuci tangan gerai Dipatiukur', 85000.00, 'struk_bohlam_led.jpg', 'ExpenseApproved', 'Struk fisik dan nominal valid sesuai ketentuan', NULL, '2024-10-24 16:30:00'),
(2, 'EXP-202410-002', 1, 1, 'Konsumsi Tamu & Barber', 'Air mineral galon dan kopi sachet untuk kenyamanan pelanggan dan kapster', 125000.00, 'struk_galon_kopi.jpg', 'ExpenseApproved', 'Disetujui untuk pemenuhan fasilitas gerai', NULL, '2024-10-24 17:00:00'),
(3, 'EXP-202410-003', 1, 1, 'Perbaikan & Perawatan', 'Servis kran wastafel keramas bocor dan penggantian seal pipa saluran', 185000.00, 'struk_servis_kran.jpg', 'ExpenseApproved', 'Kuitansi tukang lengkap dan biaya wajar', NULL, '2024-10-25 15:30:00'),
(4, 'EXP-202410-004', 1, 1, 'Perlengkapan Gerai', 'Pembelian lap microfiber dan ember cuci handuk', 350000.00, 'nota_ember_lap.jpg', 'RevisionNeeded', 'Nota tidak menyertakan stempel toko resmi dan rincian kuantitas barang belum jelas', 'Mohon lampirkan ulang kuitansi resmi atau nota bercap basah toko dengan rincian kuantitas', NULL)
ON CONFLICT (name) DO UPDATE SET
    branch_id = EXCLUDED.branch_id,
    submitted_by_id = EXCLUDED.submitted_by_id,
    category = EXCLUDED.category,
    description = EXCLUDED.description,
    amount = EXCLUDED.amount,
    receipt_filename = EXCLUDED.receipt_filename,
    claim_status = EXCLUDED.claim_status,
    audit_notes = EXCLUDED.audit_notes,
    revision_notes = EXCLUDED.revision_notes,
    reimbursed_at = EXCLUDED.reimbursed_at;

INSERT INTO brocode_store_readiness (id, branch_id, staff_user_id, record_date, opening_time, closing_time, opening_status, closing_status, checklist_cleanliness, checklist_sterilization, checklist_cash_register, checklist_ac_lights, overtime_notes)
VALUES
(1, 1, 1, '2024-10-25', 9.30, 21.15, 'StoreOpen', 'ClosedOnTime', true, true, true, true, NULL),
(2, 1, 1, '2024-10-26', 9.40, 21.45, 'StoreOpen', 'ClosedLate', true, true, true, true, 'Penyelesaian pelanggan walk-in terakhir selesai pukul 21.30 WIB dan sterilisasi total'),
(3, 2, 2, '2024-10-25', 9.35, 21.10, 'StoreOpen', 'ClosedOnTime', true, true, true, true, NULL)
ON CONFLICT (branch_id, record_date) DO UPDATE SET
    staff_user_id = EXCLUDED.staff_user_id,
    opening_time = EXCLUDED.opening_time,
    closing_time = EXCLUDED.closing_time,
    opening_status = EXCLUDED.opening_status,
    closing_status = EXCLUDED.closing_status,
    checklist_cleanliness = EXCLUDED.checklist_cleanliness,
    checklist_sterilization = EXCLUDED.checklist_sterilization,
    checklist_cash_register = EXCLUDED.checklist_cash_register,
    checklist_ac_lights = EXCLUDED.checklist_ac_lights,
    overtime_notes = EXCLUDED.overtime_notes;

INSERT INTO brocode_meeting_agenda (id, code, title, meeting_date, meeting_time, location, attendees, summary, status, locked_at)
VALUES
(1, 'AGD-202410-001', 'Rapat Koordinasi Bulanan & Evaluasi Kinerja Gerai Oktober 2024', '2024-10-28', '19:00 - 21:00 WIB', 'Ruang Rapat Kantor Pusat Brocode / Google Meet', 'Ahmad Fauzi (Owner), Hendra Wijaya (GM), Bambang Soedirgo (HR), Citra Dewi (Finance), Rina (Kasir DU)', 'Evaluasi ketercapaian target omzet Oktober, penegakan SOP kuota minimal 4 kapster per cabang, peninjauan rencana pembukaan cabang baru di Dago Pakar, dan pengawasan audit petty cash harian.', 'completed', '2024-10-28 21:00:00'),
(2, 'AGD-202411-001', 'Rapat Koordinasi Pra-Pembukaan Gerai Baru Dago Pakar', '2024-11-25', '19:00 - 20:30 WIB', 'Kantor Pusat Brocode', 'Ahmad Fauzi (Owner), Hendra Wijaya (GM), Bambang Soedirgo (HR), Citra Dewi (Finance)', 'Finalisasi kesiapan interior, perekrutan 4 kapster baru, dan pengadaan perlengkapan operasional awal gerai Dago Pakar.', 'scheduled', NULL)
ON CONFLICT (code) DO UPDATE SET
    title = EXCLUDED.title,
    meeting_date = EXCLUDED.meeting_date,
    meeting_time = EXCLUDED.meeting_time,
    location = EXCLUDED.location,
    attendees = EXCLUDED.attendees,
    summary = EXCLUDED.summary,
    status = EXCLUDED.status,
    locked_at = EXCLUDED.locked_at;

INSERT INTO brocode_action_item (id, code, meeting_id, task_description, assigned_to, deadline, status, completion_proof, completion_notes)
VALUES
(1, 'TASK-202410-01', 1, 'Penyusunan Rencana Anggaran Biaya (RAB) dan renovasi interior pembukaan cabang baru Dago Pakar', 3, '2024-11-15', 'InProgress', 'RAB_Dago_Pakar_v1.pdf', 'Penyusunan RAB draft 1 selesai 85%, menunggu konfirmasi harga kontraktor interior'),
(2, 'TASK-202410-02', 1, 'Rekrutmen dan uji kompetensi teknik pangkas untuk 2 kapster pengganti cabang Dipatiukur', 4, '2024-11-05', 'Overdue', NULL, 'Kandidat gelombang 1 belum memenuhi standar fade cut Brocode, membuka rekrutmen gelombang 2'),
(3, 'TASK-202410-03', 1, 'Rekonsiliasi rekening koran dan petty cash seluruh gerai periode Oktober 2024', 5, '2024-11-02', 'Completed', 'Laporan_PettyCash_Okt2024.xlsx', 'Seluruh voucher petty cash telah diverifikasi dan saldo fisik cocok')
ON CONFLICT (code) DO UPDATE SET
    meeting_id = EXCLUDED.meeting_id,
    task_description = EXCLUDED.task_description,
    assigned_to = EXCLUDED.assigned_to,
    deadline = EXCLUDED.deadline,
    status = EXCLUDED.status,
    completion_proof = EXCLUDED.completion_proof,
    completion_notes = EXCLUDED.completion_notes;

INSERT INTO brocode_audit_log (id, timestamp, user_id, user_name, user_role, ip_address, action_type, model_name, record_ref, res_id, details, old_value, new_value, branch_id)
VALUES
(1, '2024-10-25 09:30:00', 1, 'Rina (Kasir Dipatiukur)', 'head_cashier', '192.168.1.101', 'OPEN_STORE', 'brocode.store.readiness', 'READINESS-20241025-BR01', 1, 'Pembukaan gerai Cabang Dipatiukur tepat waktu pukul 09.30 WIB dengan verifikasi checklist lengkap', NULL, 'StoreOpen', 1),
(2, '2024-10-25 10:30:00', 1, 'Rina (Kasir Dipatiukur)', 'head_cashier', '192.168.1.101', 'RESCHEDULE_RESERVATION', 'brocode.reservation', 'BC-20241025-0001', 1, 'Penjadwalan ulang reservasi Dimas Prasetyo dari slot 14.00-15.00 ke 16.00-17.00 WIB', '14:00 - 15:00 WIB', '16:00 - 17:00 WIB', 1),
(3, '2024-10-25 14:00:00', 1, 'Rina (Kasir Dipatiukur)', 'head_cashier', '192.168.1.101', 'CREATE_RESERVATION', 'brocode.reservation', 'BC-20241025-0001', 1, 'Pembuatan reservasi jadwal pangkas pelanggan Dimas Prasetyo dengan kapster Budi Santoso', NULL, 'Confirmed', 1),
(4, '2024-10-25 15:30:00', 5, 'Citra Dewi (Finance Officer)', 'finance', '192.168.1.50', 'APPROVE_EXPENSE', 'brocode.expense.claim', 'EXP-202410-003', 3, 'Persetujuan reimbursement biaya servis kran wastafel Rp 185.000 memotong kas kecil gerai Dipatiukur', 'ExpenseSubmitted', 'ExpenseApproved', 1),
(5, '2024-10-26 08:30:00', 4, 'Bambang Soedirgo (Manager HR)', 'hr_manager', '192.168.1.30', 'APPROVE_SICK_LEAVE', 'brocode.barber.schedule', 'SCH-20241026-BBR01', 5, 'Persetujuan izin sakit Kapster Budi Santoso dan eskalasi penjadwalan ulang 3 reservasi terdampak', 'available', 'sick_leave', 1)
ON CONFLICT (id) DO NOTHING;

SELECT setval('brocode_branch_id_seq', COALESCE((SELECT MAX(id) FROM brocode_branch), 1));
SELECT setval('res_users_id_seq', COALESCE((SELECT MAX(id) FROM res_users), 1));
SELECT setval('brocode_barber_id_seq', COALESCE((SELECT MAX(id) FROM brocode_barber), 1));
SELECT setval('brocode_customer_id_seq', COALESCE((SELECT MAX(id) FROM brocode_customer), 1));
SELECT setval('brocode_service_id_seq', COALESCE((SELECT MAX(id) FROM brocode_service), 1));
SELECT setval('brocode_barber_schedule_id_seq', COALESCE((SELECT MAX(id) FROM brocode_barber_schedule), 1));
SELECT setval('brocode_reservation_id_seq', COALESCE((SELECT MAX(id) FROM brocode_reservation), 1));
SELECT setval('brocode_inventory_item_id_seq', COALESCE((SELECT MAX(id) FROM brocode_inventory_item), 1));
SELECT setval('brocode_procurement_po_id_seq', COALESCE((SELECT MAX(id) FROM brocode_procurement_po), 1));
SELECT setval('brocode_procurement_line_id_seq', COALESCE((SELECT MAX(id) FROM brocode_procurement_line), 1));
SELECT setval('brocode_expense_claim_id_seq', COALESCE((SELECT MAX(id) FROM brocode_expense_claim), 1));
SELECT setval('brocode_store_readiness_id_seq', COALESCE((SELECT MAX(id) FROM brocode_store_readiness), 1));
SELECT setval('brocode_meeting_agenda_id_seq', COALESCE((SELECT MAX(id) FROM brocode_meeting_agenda), 1));
SELECT setval('brocode_action_item_id_seq', COALESCE((SELECT MAX(id) FROM brocode_action_item), 1));
SELECT setval('brocode_audit_log_id_seq', COALESCE((SELECT MAX(id) FROM brocode_audit_log), 1));

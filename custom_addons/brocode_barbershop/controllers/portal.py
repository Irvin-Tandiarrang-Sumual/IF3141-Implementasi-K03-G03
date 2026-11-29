import json
from odoo import fields, http
from odoo.http import request


class BrocodePortalController(http.Controller):

    @http.route(['/portal', '/brocode', '/brocode/portal', '/brocode/book', '/odoo/portal'], type='http', auth='public', website=False)
    def render_portal(self, **kwargs):
        BranchModel = request.env['brocode.branch'].sudo()
        ServiceModel = request.env['brocode.service'].sudo()
        ReadinessModel = request.env['brocode.store.readiness'].sudo()
        ScheduleModel = request.env['brocode.barber.schedule'].sudo()

        branches = BranchModel.search([('is_active', '=', True)])
        services = ServiceModel.search([('is_active', '=', True)])

        today = fields.Date.context_today(BranchModel)
        readiness_records = ReadinessModel.search([
            ('branch_id', 'in', branches.ids),
            ('record_date', '=', today),
        ])
        readiness_map = {r.branch_id.id: r for r in readiness_records}

        active_schedules = ScheduleModel.search([
            ('branch_id', 'in', branches.ids),
            ('schedule_date', '=', today),
            ('availability_status', '=', 'available'),
        ])
        barber_count_by_branch = {}
        for s in active_schedules:
            barber_count_by_branch.setdefault(s.branch_id.id, set()).add(s.barber_id.id)

        branch_cards_html = []
        for b in branches:
            readiness = readiness_map.get(b.id)
            active_barbers = len(barber_count_by_branch.get(b.id, set()))
            min_quota = b.min_barber_quota

            if readiness:
                if readiness.closing_status == 'ClosedOvertime':
                    status_badge = '<span class="badge bg-danger"><i class="fa-solid fa-moon me-1"></i>Tutup (Lembur)</span>'
                elif readiness.closing_status == 'ClosedOnTime':
                    status_badge = '<span class="badge bg-secondary"><i class="fa-solid fa-moon me-1"></i>Tutup Tepat Waktu</span>'
                elif readiness.opening_status in ('StoreOpen', 'Operational'):
                    status_badge = '<span class="badge bg-success"><i class="fa-solid fa-door-open me-1"></i>Gerai Buka (Siap Layani)</span>'
                else:
                    status_badge = '<span class="badge bg-warning text-dark"><i class="fa-solid fa-broom me-1"></i>Persiapan Buka</span>'
            else:
                status_badge = '<span class="badge bg-info text-dark"><i class="fa-solid fa-clock me-1"></i>Menunggu Verifikasi Buka</span>'

            if active_barbers < min_quota:
                staffing_badge = f'<span class="badge bg-danger"><i class="fa-solid fa-triangle-exclamation me-1"></i>Defisit Kuota ({active_barbers}/{min_quota} Kapster)</span>'
            else:
                staffing_badge = f'<span class="badge bg-success"><i class="fa-solid fa-users me-1"></i>Kuota Terpenuhi ({active_barbers} Kapster)</span>'

            card = f'''
            <div class="col-md-4">
                <div class="p-3 border rounded bg-dark border-secondary h-100 d-flex flex-column justify-content-between">
                    <div>
                        <div class="d-flex justify-content-between align-items-start mb-2">
                            <h5 class="text-warning mb-0">{b.name}</h5>
                            <span class="badge bg-dark border text-muted">{b.code}</span>
                        </div>
                        <p class="text-muted small mb-2"><i class="fa-solid fa-location-dot me-1"></i>{b.address}</p>
                        <p class="text-muted small mb-3"><i class="fa-solid fa-phone me-1"></i>{b.phone_number}</p>
                        <hr class="border-secondary my-2">
                        <p class="mb-1 text-white small"><strong>Jam Buka:</strong> {b.operating_hours}</p>
                        <p class="mb-1 text-white small"><strong>Kapasitas Kursi:</strong> {b.seating_capacity} Kursi</p>
                        <p class="mb-1 text-white small"><strong>Kuota Min. Kapster:</strong> {b.min_barber_quota} Kapster</p>
                    </div>
                    <div class="mt-3 pt-2 border-top border-secondary d-flex flex-wrap gap-2">
                        {status_badge}
                        {staffing_badge}
                    </div>
                </div>
            </div>
            '''
            branch_cards_html.append(card)
        branch_cards_rendered = "".join(branch_cards_html)

        html_content = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Brocode Barbershop - Online Booking &amp; Self-Service Portal</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        :root {{
            --bg-dark: #12161a;
            --card-dark: #1b2127;
            --accent-gold: #d4af37;
            --accent-hover: #b8972e;
            --text-light: #f8f9fa;
            --text-muted: #9aa0a6;
            --border-color: #2c353d;
        }}
        body {{
            background-color: var(--bg-dark);
            color: var(--text-light);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            min-height: 100vh;
        }}
        .navbar-brand {{
            font-weight: 800;
            letter-spacing: 1.5px;
            color: var(--accent-gold) !important;
        }}
        .hero-banner {{
            background: linear-gradient(135deg, #1b2127 0%, #0d1013 100%);
            border-bottom: 2px solid var(--accent-gold);
            padding: 40px 0;
            margin-bottom: 30px;
        }}
        .nav-pills .nav-link {{
            color: var(--text-muted);
            border-radius: 8px;
            padding: 10px 20px;
            font-weight: 600;
            margin-right: 10px;
        }}
        .nav-pills .nav-link.active {{
            background-color: var(--accent-gold);
            color: #000;
        }}
        .portal-card {{
            background-color: var(--card-dark);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 25px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.3);
        }}
        .form-control, .form-select {{
            background-color: #242c34;
            border: 1px solid var(--border-color);
            color: #fff;
            border-radius: 8px;
            padding: 12px 15px;
        }}
        .form-control:focus, .form-select:focus {{
            background-color: #28323c;
            border-color: var(--accent-gold);
            color: #fff;
            box-shadow: 0 0 0 0.25rem rgba(212, 175, 55, 0.25);
        }}
        .btn-gold {{
            background-color: var(--accent-gold);
            color: #000;
            font-weight: 700;
            border: none;
            border-radius: 8px;
            padding: 12px 25px;
            transition: all 0.2s ease-in-out;
        }}
        .btn-gold:hover {{
            background-color: var(--accent-hover);
            color: #000;
            transform: translateY(-1px);
        }}
        .slot-pill {{
            cursor: pointer;
            border: 1px solid var(--accent-gold);
            color: var(--accent-gold);
            background: rgba(212, 175, 55, 0.05);
            border-radius: 20px;
            padding: 8px 16px;
            margin: 4px;
            display: inline-block;
            font-weight: 600;
            transition: all 0.2s;
        }}
        .slot-pill:hover, .slot-pill.active {{
            background-color: var(--accent-gold);
            color: #000;
        }}
        .alert-box {{
            display: none;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 20px;
        }}
        .badge-status {{
            font-size: 0.9rem;
            padding: 6px 12px;
            border-radius: 6px;
        }}
        .timer-badge {{
            background-color: #dc3545;
            color: #fff;
            font-weight: bold;
            padding: 6px 12px;
            border-radius: 6px;
            animation: pulse 1s infinite alternate;
        }}
        @keyframes pulse {{
            from {{ opacity: 0.8; }}
            to {{ opacity: 1; }}
        }}
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-black py-3 border-bottom border-dark">
        <div class="container">
            <a class="navbar-brand" href="/brocode">
                <i class="fa-solid fa-scissors me-2"></i>BROCODE BARBERSHOP
            </a>
            <span class="badge bg-secondary">Integrated Odoo 18.0 SI</span>
        </div>
    </nav>

    <div class="hero-banner">
        <div class="container">
            <h1 class="display-6 fw-bold text-white mb-2">Sistem Reservasi &amp; Portal Mandiri Pelanggan</h1>
            <p class="text-muted mb-0">Platform Pemesanan Terpusat, Penjadwalan Ulang, dan Pemantauan Layanan Brocode Barbershop (FR-01 s.d. FR-04 &amp; FR-16)</p>
        </div>
    </div>

    <div class="container mb-5">
        <ul class="nav nav-pills mb-4" id="portalTabs" role="tablist">
            <li class="nav-item">
                <button class="nav-link active" id="book-tab" data-bs-toggle="pill" data-bs-target="#book-pane" type="button">
                    <i class="fa-solid fa-calendar-plus me-2"></i>Pesan Jadwal (Booking)
                </button>
            </li>
            <li class="nav-item">
                <button class="nav-link" id="manage-tab" data-bs-toggle="pill" data-bs-target="#manage-pane" type="button">
                    <i class="fa-solid fa-ticket me-2"></i>Cek &amp; Kelola Reservasi (Reschedule/Batal)
                </button>
            </li>
            <li class="nav-item">
                <button class="nav-link" id="ops-tab" data-bs-toggle="pill" data-bs-target="#ops-pane" type="button">
                    <i class="fa-solid fa-store me-2"></i>Kesiapan Gerai Cabang (FR-13)
                </button>
            </li>
        </ul>

        <div class="tab-content" id="portalTabContent">
            <!-- TAB 1: BOOKING RESERVATION -->
            <div class="tab-pane fade show active" id="book-pane" role="tabpanel">
                <div class="row">
                    <div class="col-lg-8">
                        <div class="portal-card mb-4">
                            <h4 class="text-white mb-4"><i class="fa-solid fa-chair text-warning me-2"></i>Formulir Reservasi Layanan</h4>
                            
                            <div id="bookingAlert" class="alert-box alert alert-danger" role="alert"></div>
                            <div id="bookingSuccess" class="alert-box alert alert-success" role="alert"></div>

                            <form id="reservationForm">
                                <div class="row g-3 mb-3">
                                    <div class="col-md-6">
                                        <label class="form-label text-muted">1. Pilih Cabang Gerai</label>
                                        <select class="form-select" id="selBranch" required onchange="loadBarbers()">
                                            <option value="">-- Pilih Cabang --</option>
                                            {"".join(f'<option value="{b.id}">{b.name} ({b.operating_hours})</option>' for b in branches)}
                                        </select>
                                    </div>
                                    <div class="col-md-6">
                                        <label class="form-label text-muted">2. Paket Layanan</label>
                                        <select class="form-select" id="selService" required onchange="updatePrice()">
                                            <option value="" data-price="0">-- Pilih Paket Layanan --</option>
                                            {"".join(f'<option value="{s.id}" data-price="{s.price}">{s.name} - Rp{s.price:,.0f} ({s.duration_minutes} mnt)</option>' for s in services)}
                                        </select>
                                    </div>
                                </div>

                                <div class="row g-3 mb-3">
                                    <div class="col-md-6">
                                        <label class="form-label text-muted">3. Pilih Kapster (Barber)</label>
                                        <select class="form-select" id="selBarber" required onchange="loadSlots()">
                                            <option value="">-- Pilih Cabang Terlebih Dahulu --</option>
                                        </select>
                                    </div>
                                    <div class="col-md-6">
                                        <label class="form-label text-muted">4. Tanggal Kunjungan</label>
                                        <input type="date" class="form-control" id="targetDate" required onchange="loadSlots()">
                                    </div>
                                </div>

                                <div class="mb-4">
                                    <label class="form-label text-muted">5. Pilih Slot Jam Layanan (Zero-Conflict Scheduling)</label>
                                    <div id="slotsContainer" class="p-3 border rounded bg-dark" style="min-height: 60px;">
                                        <small class="text-muted">Pilih cabang, kapster, dan tanggal untuk melihat slot tersedia.</small>
                                    </div>
                                    <input type="hidden" id="selectedTime" required>
                                </div>

                                <hr class="border-secondary my-4">

                                <div class="row g-3 mb-4">
                                    <div class="col-md-6">
                                        <label class="form-label text-muted">Nama Lengkap Pelanggan</label>
                                        <input type="text" class="form-control" id="custName" placeholder="Contoh: Dimas Prasetyo" required>
                                    </div>
                                    <div class="col-md-6">
                                        <label class="form-label text-muted">Nomor WhatsApp (Aktif)</label>
                                        <input type="tel" class="form-control" id="custPhone" placeholder="Contoh: 081234567890" required>
                                        <small class="text-muted">Wajib nomor WA Indonesia valid (10-14 digit, diawali 08 atau 628).</small>
                                    </div>
                                </div>

                                <div id="lockTimerRow" class="mb-3 d-none">
                                    <div class="d-flex align-items-center justify-content-between p-3 bg-dark border border-warning rounded">
                                        <div>
                                            <i class="fa-solid fa-lock text-warning me-2"></i>
                                            <span>Slot waktu terkunci secara eksklusif. Selesaikan konfirmasi dalam:</span>
                                        </div>
                                        <span class="timer-badge" id="lockCountdown">05:00</span>
                                    </div>
                                </div>

                                <div class="d-flex gap-3">
                                    <button type="button" class="btn btn-warning flex-grow-1" id="btnLockSlot" onclick="lockSlot()">
                                        <i class="fa-solid fa-lock me-2"></i>Kunci Slot Waktu (5 Menit)
                                    </button>
                                    <button type="button" class="btn btn-gold flex-grow-1 d-none" id="btnConfirmBooking" onclick="confirmBooking()">
                                        <i class="fa-solid fa-check-circle me-2"></i>Konfirmasi Pemesanan Resmi
                                    </button>
                                </div>
                            </form>
                        </div>
                    </div>

                    <div class="col-lg-4">
                        <div class="portal-card mb-4">
                            <h5 class="text-white mb-3"><i class="fa-solid fa-receipt text-warning me-2"></i>Ringkasan Transaksi</h5>
                            <ul class="list-group list-group-flush bg-transparent">
                                <li class="list-group-item bg-transparent text-white d-flex justify-content-between px-0">
                                    <span class="text-muted">Estimasi Biaya:</span>
                                    <strong id="summaryPrice">Rp0</strong>
                                </li>
                                <li class="list-group-item bg-transparent text-white d-flex justify-content-between px-0">
                                    <span class="text-muted">Status Slot:</span>
                                    <span id="summaryStatus" class="badge bg-secondary">Belum Dipilih</span>
                                </li>
                                <li class="list-group-item bg-transparent text-white d-flex justify-content-between px-0">
                                    <span class="text-muted">Kode Booking:</span>
                                    <span id="summaryCode" class="text-warning font-monospace">-</span>
                                </li>
                            </ul>
                            <div class="mt-4 p-3 bg-dark rounded border border-secondary">
                                <small class="text-muted d-block mb-2"><i class="fa-solid fa-shield-halved text-success me-1"></i><strong>Jaminan Zero-Conflict:</strong></small>
                                <small class="text-muted">Penguncian row-level locking otomatis mencegah pemesanan ganda. Pembatalan/reschedule dapat dilakukan maksimal 2 jam sebelum jam layanan.</small>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- TAB 2: MANAGE / RESCHEDULE / CANCEL -->
            <div class="tab-pane fade" id="manage-pane" role="tabpanel">
                <div class="row">
                    <div class="col-lg-6 mx-auto">
                        <div class="portal-card mb-4">
                            <h4 class="text-white mb-4"><i class="fa-solid fa-magnifying-glass text-warning me-2"></i>Lacak &amp; Kelola Reservasi</h4>
                            <div class="mb-3">
                                <label class="form-label text-muted">Kode Booking Resmi</label>
                                <input type="text" class="form-control font-monospace" id="searchCode" placeholder="Contoh: BC-20241025-0001" required>
                            </div>
                            <div class="mb-4">
                                <label class="form-label text-muted">Nomor WhatsApp Terdaftar</label>
                                <input type="tel" class="form-control" id="searchPhone" placeholder="Contoh: 081234567890" required>
                            </div>
                            <button type="button" class="btn btn-gold w-100" onclick="searchBooking()">
                                <i class="fa-solid fa-search me-2"></i>Cari Data Pemesanan
                            </button>
                        </div>

                        <div id="bookingResultCard" class="portal-card d-none">
                            <div class="d-flex justify-content-between align-items-center mb-3">
                                <h5 class="text-white mb-0" id="resCardTitle">Detail Reservasi</h5>
                                <span class="badge badge-status bg-success" id="resCardStatus">Confirmed</span>
                            </div>
                            <table class="table table-dark table-sm mb-4">
                                <tr><td class="text-muted">Nama:</td><td id="resCustName">-</td></tr>
                                <tr><td class="text-muted">Cabang:</td><td id="resBranchName">-</td></tr>
                                <tr><td class="text-muted">Kapster:</td><td id="resBarberName">-</td></tr>
                                <tr><td class="text-muted">Layanan:</td><td id="resServiceName">-</td></tr>
                                <tr><td class="text-muted">Waktu:</td><td id="resServiceTime" class="text-warning fw-bold">-</td></tr>
                                <tr><td class="text-muted">Total:</td><td id="resTotalAmount">-</td></tr>
                            </table>

                            <div class="border-top border-secondary pt-3">
                                <h6 class="text-white mb-2">Aksi Mandiri:</h6>
                                <div class="mb-3">
                                    <label class="form-label text-muted small">Jadwal Pengganti (Reschedule - FR-02):</label>
                                    <input type="text" class="form-control form-control-sm mb-2" id="rescheduleNewTime" placeholder="YYYY-MM-DD HH:MM:SS">
                                    <button class="btn btn-sm btn-outline-warning w-100 mb-2" onclick="rescheduleBooking()">
                                        <i class="fa-solid fa-arrows-rotate me-1"></i>Ajukan Reschedule Jadwal
                                    </button>
                                </div>
                                <div>
                                    <label class="form-label text-muted small">Alasan Pembatalan (FR-03):</label>
                                    <input type="text" class="form-control form-control-sm mb-2" id="cancelReason" placeholder="Contoh: Ada keperluan mendadak">
                                    <button class="btn btn-sm btn-outline-danger w-100" onclick="cancelBooking()">
                                        <i class="fa-solid fa-ban me-1"></i>Batalkan Reservasi
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- TAB 3: STORE READINESS STATUS -->
            <div class="tab-pane fade" id="ops-pane" role="tabpanel">
                <div class="portal-card">
                    <h4 class="text-white mb-4"><i class="fa-solid fa-clock text-warning me-2"></i>Status Kesiapan Fisik Gerai Harian (FR-13 &amp; FR-16)</h4>
                    <div class="row g-4">
                        {branch_cards_rendered}
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        let lockedReservation = null;
        let countdownInterval = null;

        document.getElementById('targetDate').value = new Date().toISOString().split('T')[0];

        async function loadBarbers() {{
            const branchId = document.getElementById('selBranch').value;
            const selBarber = document.getElementById('selBarber');
            selBarber.innerHTML = '<option value="">-- Memuat Kapster... --</option>';
            if (!branchId) {{
                selBarber.innerHTML = '<option value="">-- Pilih Cabang Terlebih Dahulu --</option>';
                return;
            }}
            try {{
                const res = await fetch(`/api/v1/catalog/barbers?branch_id=${{branchId}}`);
                const data = await res.json();
                if (data.status === 'success') {{
                    selBarber.innerHTML = '<option value="">-- Pilih Kapster --</option>' +
                        data.data.map(b => `<option value="${{b.id}}">${{b.name}} (${{b.specialization}})</option>`).join('');
                }}
            }} catch (err) {{
                selBarber.innerHTML = '<option value="">Gagal memuat kapster</option>';
            }}
        }}

        async function loadSlots() {{
            const barberId = document.getElementById('selBarber').value;
            const targetDate = document.getElementById('targetDate').value;
            const container = document.getElementById('slotsContainer');
            if (!barberId || !targetDate) return;

            container.innerHTML = '<span class="text-muted">Memuat slot tersedia...</span>';
            try {{
                const res = await fetch(`/api/v1/catalog/slots?barber_id=${{barberId}}&date=${{targetDate}}`);
                const data = await res.json();
                if (data.status === 'success' && data.data.length > 0) {{
                    container.innerHTML = data.data.map(s => 
                        `<span class="slot-pill" onclick="selectSlot(this, '${{s.datetime}}')">${{s.time}}</span>`
                    ).join('');
                }} else {{
                    container.innerHTML = '<span class="text-warning">Tidak ada slot tersedia untuk tanggal ini.</span>';
                }}
            }} catch (err) {{
                container.innerHTML = '<span class="text-danger">Gagal memuat slot.</span>';
            }}
        }}

        function selectSlot(el, datetimeStr) {{
            document.querySelectorAll('.slot-pill').forEach(p => p.classList.remove('active'));
            el.classList.add('active');
            document.getElementById('selectedTime').value = datetimeStr;
            document.getElementById('summaryStatus').innerText = 'Slot Dipilih';
            document.getElementById('summaryStatus').className = 'badge bg-warning text-dark';
        }}

        function updatePrice() {{
            const sel = document.getElementById('selService');
            const opt = sel.options[sel.selectedIndex];
            const price = parseFloat(opt.getAttribute('data-price') || 0);
            document.getElementById('summaryPrice').innerText = 'Rp' + price.toLocaleString('id-ID');
        }}

        async function lockSlot() {{
            const alertBox = document.getElementById('bookingAlert');
            alertBox.style.display = 'none';

            const payload = {{
                branch_id: document.getElementById('selBranch').value,
                service_id: document.getElementById('selService').value,
                barber_id: document.getElementById('selBarber').value,
                service_time: document.getElementById('selectedTime').value,
                customer_name: document.getElementById('custName').value,
                phone_number: document.getElementById('custPhone').value
            }};

            if (!payload.branch_id || !payload.service_id || !payload.barber_id || !payload.service_time || !payload.customer_name || !payload.phone_number) {{
                alertBox.innerText = 'Mohon lengkapi seluruh formulir pemesanan.';
                alertBox.style.display = 'block';
                return;
            }}

            try {{
                const res = await fetch('/api/v1/reservations/lock', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify(payload)
                }});
                const result = await res.json();
                if (result.status === 'success') {{
                    lockedReservation = result.data;
                    document.getElementById('summaryCode').innerText = result.data.booking_code;
                    document.getElementById('summaryStatus').innerText = 'Locked (5 mnt)';
                    document.getElementById('summaryStatus').className = 'badge bg-danger';

                    document.getElementById('btnLockSlot').classList.add('d-none');
                    document.getElementById('btnConfirmBooking').classList.remove('d-none');
                    document.getElementById('lockTimerRow').classList.remove('d-none');

                    startCountdown(300);
                }} else {{
                    alertBox.innerText = result.message || 'Gagal mengunci slot.';
                    alertBox.style.display = 'block';
                }}
            }} catch (err) {{
                alertBox.innerText = 'Terjadi kesalahan jaringan atau server.';
                alertBox.style.display = 'block';
            }}
        }}

        function startCountdown(seconds) {{
            let remaining = seconds;
            const timerEl = document.getElementById('lockCountdown');
            clearInterval(countdownInterval);
            countdownInterval = setInterval(() => {{
                remaining--;
                if (remaining <= 0) {{
                    clearInterval(countdownInterval);
                    timerEl.innerText = 'EXPIRED';
                    alert('Sesi penguncian slot telah berakhir (5 menit). Silakan ulangi pemesanan.');
                    location.reload();
                }} else {{
                    const m = Math.floor(remaining / 60);
                    const s = remaining % 60;
                    timerEl.innerText = `${{m < 10 ? '0' : ''}}${{m}}:${{s < 10 ? '0' : ''}}${{s}}`;
                }}
            }}, 1000);
        }}

        async function confirmBooking() {{
            if (!lockedReservation) return;
            const payload = {{
                booking_code: lockedReservation.booking_code,
                phone_number: document.getElementById('custPhone').value
            }};
            try {{
                const res = await fetch('/api/v1/reservations/confirm', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify(payload)
                }});
                const result = await res.json();
                if (result.status === 'success') {{
                    clearInterval(countdownInterval);
                    document.getElementById('lockTimerRow').classList.add('d-none');
                    document.getElementById('btnConfirmBooking').classList.add('d-none');
                    document.getElementById('bookingSuccess').innerHTML = 
                        `<strong>Pemesanan Berhasil Terkonfirmasi!</strong><br>Kode Booking Anda: <strong>${{result.data.booking_code}}</strong>.<br>Simpan kode ini untuk keperluan reschedule atau pembatalan.`;
                    document.getElementById('bookingSuccess').style.display = 'block';
                    document.getElementById('summaryStatus').innerText = 'Confirmed';
                    document.getElementById('summaryStatus').className = 'badge bg-success';
                }} else {{
                    alert(result.message);
                }}
            }} catch (err) {{
                alert('Gagal mengonfirmasi booking.');
            }}
        }}

        async function searchBooking() {{
            const code = document.getElementById('searchCode').value.trim();
            const phone = document.getElementById('searchPhone').value.trim();
            if (!code || !phone) {{
                alert('Mohon isi kode booking dan nomor WA.');
                return;
            }}
            try {{
                const res = await fetch(`/api/v1/reservations/search?booking_code=${{encodeURIComponent(code)}}&phone_number=${{encodeURIComponent(phone)}}`);
                const result = await res.json();
                if (result.status === 'success') {{
                    const d = result.data;
                    document.getElementById('resCustName').innerText = d.customer_name;
                    document.getElementById('resBranchName').innerText = d.branch_name;
                    document.getElementById('resBarberName').innerText = d.barber_name;
                    document.getElementById('resServiceName').innerText = d.service_name;
                    document.getElementById('resServiceTime').innerText = d.service_time;
                    document.getElementById('resTotalAmount').innerText = 'Rp' + parseFloat(d.total_price).toLocaleString('id-ID');
                    document.getElementById('resCardStatus').innerText = d.status;
                    document.getElementById('bookingResultCard').classList.remove('d-none');
                }} else {{
                    alert(result.message || 'Data tidak ditemukan.');
                }}
            }} catch (err) {{
                alert('Gagal menghubungi server.');
            }}
        }}

        async function rescheduleBooking() {{
            const code = document.getElementById('searchCode').value.trim();
            const phone = document.getElementById('searchPhone').value.trim();
            const newTime = document.getElementById('rescheduleNewTime').value.trim();
            if (!newTime) {{
                alert('Masukkan jadwal baru dengan format YYYY-MM-DD HH:MM:SS');
                return;
            }}
            try {{
                const res = await fetch('/api/v1/reservations/reschedule', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{booking_code: code, phone_number: phone, new_service_time: newTime}})
                }});
                const result = await res.json();
                alert(result.message);
                if (result.status === 'success') searchBooking();
            }} catch (err) {{
                alert('Gagal melakukan reschedule.');
            }}
        }}

        async function cancelBooking() {{
            const code = document.getElementById('searchCode').value.trim();
            const phone = document.getElementById('searchPhone').value.trim();
            const reason = document.getElementById('cancelReason').value.trim() || 'Pembatalan oleh pelanggan';
            if (!confirm('Apakah Anda yakin ingin membatalkan reservasi ini?')) return;
            try {{
                const res = await fetch('/api/v1/reservations/cancel', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{booking_code: code, phone_number: phone, cancellation_reason: reason}})
                }});
                const result = await res.json();
                alert(result.message);
                if (result.status === 'success') searchBooking();
            }} catch (err) {{
                alert('Gagal membatalkan reservasi.');
            }}
        }}
    </script>
</body>
</html>
"""
        return request.make_response(html_content, [('Content-Type', 'text/html; charset=utf-8')])

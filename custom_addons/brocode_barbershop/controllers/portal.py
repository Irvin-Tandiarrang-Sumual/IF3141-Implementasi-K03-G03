import base64
import html
import os
from odoo import fields, http
from odoo.http import request


class BrocodePortalController(http.Controller):

    @http.route('/brocode/logo', type='http', auth='public', website=False)
    def serve_brand_logo(self, **kwargs):
        config = request.env['brocode.system.config'].sudo().search([], limit=1)
        if config and config.brand_logo:
            raw = base64.b64decode(config.brand_logo)
            return request.make_response(
                raw,
                [
                    ('Content-Type', 'image/jpeg'),
                    ('Cache-Control', 'public, max-age=3600'),
                ],
            )
        addon_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        logo_path = os.path.join(addon_dir, 'static', 'src', 'img', 'brocode_logo.jpg')
        if os.path.isfile(logo_path):
            with open(logo_path, 'rb') as fh:
                return request.make_response(
                    fh.read(),
                    [
                        ('Content-Type', 'image/jpeg'),
                        ('Cache-Control', 'public, max-age=3600'),
                    ],
                )
        return request.not_found()

    @http.route(['/portal', '/brocode', '/brocode/portal', '/brocode/book', '/odoo/portal'], type='http', auth='public', website=False)
    def render_portal(self, **kwargs):
        BranchModel = request.env['brocode.branch'].sudo()
        ServiceModel = request.env['brocode.service'].sudo()
        BarberModel = request.env['brocode.barber'].sudo()
        ReadinessModel = request.env['brocode.store.readiness'].sudo()
        ScheduleModel = request.env['brocode.barber.schedule'].sudo()
        cfg = request.env['brocode.system.config'].sudo().get_config()

        brand_name = html.escape(cfg['company_name'])
        lock_minutes = int(cfg['slot_lock_duration_minutes'])
        lock_seconds = lock_minutes * 60
        min_advance_hours = int(cfg['min_booking_advance_hours'])
        max_reschedule = int(cfg['max_reschedule_allowed'])
        announcement_text = html.escape(cfg.get('portal_announcement') or '')
        announcement_html = (
            f'''<div class="bc-announcement mb-4">
                    <i class="fa-solid fa-bullhorn"></i>
                    <span>{announcement_text}</span>
                </div>'''
            if announcement_text else ''
        )

        branches = BranchModel.search([('is_active', '=', True)])
        services = ServiceModel.search([('is_active', '=', True)])
        all_barbers = BarberModel.search([('is_active', '=', True)])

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
                    status_badge = '<span class="bc-pill bc-pill-danger"><i class="fa-solid fa-moon"></i> Tutup (Lembur)</span>'
                elif readiness.closing_status == 'ClosedOnTime':
                    status_badge = '<span class="bc-pill bc-pill-neutral"><i class="fa-solid fa-moon"></i> Tutup Tepat Waktu</span>'
                elif readiness.opening_status in ('StoreOpen', 'Operational'):
                    status_badge = '<span class="bc-pill bc-pill-success"><i class="fa-solid fa-door-open"></i> Gerai Buka &amp; Siap Layani</span>'
                else:
                    status_badge = '<span class="bc-pill bc-pill-warning"><i class="fa-solid fa-broom"></i> Persiapan Buka</span>'
            else:
                status_badge = '<span class="bc-pill bc-pill-info"><i class="fa-solid fa-clock"></i> Menunggu Verifikasi Buka</span>'

            if active_barbers < min_quota:
                staffing_badge = f'<span class="bc-pill bc-pill-danger"><i class="fa-solid fa-triangle-exclamation"></i> Defisit ({active_barbers}/{min_quota} Kapster)</span>'
            else:
                staffing_badge = f'<span class="bc-pill bc-pill-success"><i class="fa-solid fa-users"></i> Kuota Aman ({active_barbers}/{min_quota} Kapster)</span>'

            b_name = html.escape(b.name)
            b_code = html.escape(b.code)
            b_addr = html.escape(b.address or '')
            b_phone = html.escape(b.phone_number or '')
            b_hours = html.escape(b.operating_hours or '')

            card = f'''
            <div class="col-md-6 col-lg-4">
                <div class="bc-branch-card h-100 d-flex flex-column justify-content-between">
                    <div>
                        <div class="d-flex justify-content-between align-items-start gap-2 mb-3">
                            <h5 class="bc-branch-title mb-0">{b_name}</h5>
                            <span class="bc-code-chip">{b_code}</span>
                        </div>
                        <p class="bc-text-secondary small mb-2"><i class="fa-solid fa-location-dot bc-gold me-2"></i>{b_addr}</p>
                        <p class="bc-text-secondary small mb-3"><i class="fa-solid fa-phone bc-gold me-2"></i>{b_phone}</p>
                        <div class="bc-meta-grid">
                            <div class="bc-meta-item">
                                <span class="bc-meta-label">Jam Operasional</span>
                                <span class="bc-meta-val">{b_hours}</span>
                            </div>
                            <div class="bc-meta-item">
                                <span class="bc-meta-label">Kapasitas</span>
                                <span class="bc-meta-val">{b.seating_capacity} Kursi · Min {b.min_barber_quota} Kapster</span>
                            </div>
                        </div>
                    </div>
                    <div class="mt-4 pt-3 bc-border-top">
                        <div class="d-flex flex-wrap gap-2 mb-3">
                            {status_badge}
                            {staffing_badge}
                        </div>
                        <button type="button" class="btn bc-btn-outline-gold w-100 btn-sm" onclick="bookAtBranch('{b.id}')">
                            <i class="fa-solid fa-calendar-check me-2"></i>Pesan di Cabang Ini
                        </button>
                    </div>
                </div>
            </div>
            '''
            branch_cards_html.append(card)
        branch_cards_rendered = "".join(branch_cards_html)

        branch_options = "".join(
            f'<option value="{b.id}" data-name="{html.escape(b.name)}">{html.escape(b.name)} ({html.escape(b.operating_hours)})</option>'
            for b in branches
        )
        service_options = "".join(
            f'<option value="{s.id}" data-price="{s.price}" data-duration="{s.duration_minutes}" data-name="{html.escape(s.name)}">'
            f'{html.escape(s.name)} — Rp{s.price:,.0f} ({s.duration_minutes} mnt)</option>'
            for s in services
        )
        barber_pref_options = "".join(
            f'<option value="{bb.id}">{html.escape(bb.name)} — {html.escape(bb.branch_id.name)} ({html.escape(bb.specialization)})</option>'
            for bb in all_barbers
        )

        html_content = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{brand_name} — Portal Reservasi Pelanggan</title>
    <link rel="icon" type="image/jpeg" href="/brocode/logo">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css">
    <style>
        :root {{
            --bg-canvas: #0B0F14;
            --bg-surface: #141A22;
            --bg-surface-2: #1B232E;
            --bg-input: #0F141B;
            --border-subtle: #2B3544;
            --border-strong: #3E4C60;
            --text-primary: #F8FAFC;
            --text-secondary: #CBD5E1;
            --text-helper: #94A3B8;
            --gold: #E5C158;
            --gold-hover: #F0CF6B;
            --gold-soft: rgba(229, 193, 88, 0.14);
            --gold-border: rgba(229, 193, 88, 0.42);
            --success-bg: rgba(16, 185, 129, 0.16);
            --success-text: #6EE7B7;
            --success-border: rgba(16, 185, 129, 0.45);
            --danger-bg: rgba(239, 68, 68, 0.16);
            --danger-text: #FCA5A5;
            --danger-border: rgba(239, 68, 68, 0.48);
            --warning-bg: rgba(245, 158, 11, 0.16);
            --warning-text: #FCD34D;
            --warning-border: rgba(245, 158, 11, 0.45);
            --info-bg: rgba(56, 189, 248, 0.16);
            --info-text: #7DD3FC;
            --info-border: rgba(56, 189, 248, 0.45);
        }}

        * {{ box-sizing: border-box; }}
        :focus-visible {{
            outline: 3px solid var(--gold) !important;
            outline-offset: 2px;
        }}

        body {{
            background-color: var(--bg-canvas);
            color: var(--text-primary);
            font-family: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            min-height: 100vh;
            line-height: 1.6;
            -webkit-font-smoothing: antialiased;
        }}

        .bc-gold {{ color: var(--gold) !important; }}
        .bc-text-primary {{ color: var(--text-primary) !important; }}
        .bc-text-secondary {{ color: var(--text-secondary) !important; }}
        .bc-text-helper {{ color: var(--text-helper) !important; }}
        .bc-border-top {{ border-top: 1px solid var(--border-subtle); }}

        /* Navbar */
        .bc-navbar {{
            background-color: rgba(11, 15, 20, 0.94);
            backdrop-filter: blur(12px);
            border-bottom: 1px solid var(--border-subtle);
            position: sticky;
            top: 0;
            z-index: 1030;
        }}
        .bc-brand-title {{
            font-weight: 800;
            letter-spacing: 0.06em;
            color: var(--gold);
            font-size: 1.08rem;
            line-height: 1.1;
        }}
        .bc-brand-sub {{
            font-size: 0.74rem;
            color: var(--text-secondary);
            font-weight: 500;
        }}
        .bc-logo-nav {{
            width: 44px;
            height: 44px;
            object-fit: cover;
            border-radius: 10px;
            border: 1.5px solid var(--gold-border);
        }}

        /* Hero */
        .bc-hero {{
            background: radial-gradient(circle at top right, rgba(229, 193, 88, 0.12), transparent 52%),
                        linear-gradient(180deg, #121821 0%, var(--bg-canvas) 100%);
            border-bottom: 1px solid var(--border-subtle);
            padding: 2.5rem 0 2rem;
        }}
        .bc-hero-logo {{
            width: 84px;
            height: 84px;
            object-fit: cover;
            border-radius: 16px;
            border: 2px solid var(--gold);
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45);
        }}
        .bc-hero-badge {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 6px 14px;
            border-radius: 999px;
            background: var(--gold-soft);
            border: 1px solid var(--gold-border);
            color: var(--gold);
            font-size: 0.78rem;
            font-weight: 700;
            margin-bottom: 0.75rem;
        }}
        .bc-hero h1 {{
            color: #FFFFFF;
            font-weight: 800;
            font-size: clamp(1.55rem, 2.6vw, 2.15rem);
            letter-spacing: -0.02em;
            margin-bottom: 0.5rem;
        }}
        .bc-hero-lead {{
            color: var(--text-secondary);
            font-size: 0.96rem;
            max-width: 680px;
            margin-bottom: 0;
        }}

        /* Announcement Banner */
        .bc-announcement {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 14px 18px;
            border-radius: 14px;
            background: var(--warning-bg);
            border: 1px solid var(--warning-border);
            color: #FEF3C7;
            font-weight: 600;
            font-size: 0.92rem;
        }}
        .bc-announcement i {{ color: var(--warning-text); font-size: 1.1rem; }}

        /* Tabs */
        .bc-tabs {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            background: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            padding: 8px;
            border-radius: 16px;
        }}
        .bc-tabs .nav-link {{
            color: var(--text-secondary);
            font-weight: 700;
            font-size: 0.9rem;
            padding: 11px 18px;
            border-radius: 11px;
            border: 1px solid transparent;
            transition: all 0.18s ease;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }}
        .bc-tabs .nav-link:hover {{
            color: #FFFFFF;
            background: var(--bg-surface-2);
        }}
        .bc-tabs .nav-link.active {{
            background: var(--gold);
            color: #0B0F14;
            box-shadow: 0 4px 16px rgba(229, 193, 88, 0.28);
        }}

        /* Cards */
        .bc-card {{
            background-color: var(--bg-surface);
            border: 1px solid var(--border-subtle);
            border-radius: 18px;
            padding: 1.75rem;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.28);
        }}
        .bc-card-gold {{
            border-color: var(--gold-border);
            background: linear-gradient(180deg, #171F2A 0%, var(--bg-surface) 100%);
        }}
        .bc-section-head {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding-bottom: 1rem;
            margin-bottom: 1.5rem;
            border-bottom: 1px solid var(--border-subtle);
        }}
        .bc-section-head h4 {{
            color: #FFFFFF;
            font-weight: 800;
            font-size: 1.15rem;
            margin: 0;
        }}

        /* Step labels & Form controls */
        .bc-step-label {{
            display: flex;
            align-items: center;
            gap: 8px;
            color: var(--text-primary);
            font-weight: 700;
            font-size: 0.86rem;
            margin-bottom: 0.5rem;
        }}
        .bc-step-num {{
            width: 22px;
            height: 22px;
            border-radius: 999px;
            background: var(--gold-soft);
            border: 1px solid var(--gold-border);
            color: var(--gold);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.75rem;
            font-weight: 800;
        }}
        .bc-input, .bc-select, .bc-textarea {{
            background-color: var(--bg-input) !important;
            border: 1.5px solid var(--border-strong) !important;
            color: #FFFFFF !important;
            border-radius: 12px !important;
            padding: 12px 14px !important;
            font-size: 0.94rem !important;
            font-weight: 500;
            transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }}
        .bc-input::placeholder, .bc-textarea::placeholder {{
            color: #94A3B8 !important;
            opacity: 1 !important;
        }}
        .bc-input:focus, .bc-select:focus, .bc-textarea:focus {{
            border-color: var(--gold) !important;
            box-shadow: 0 0 0 3px rgba(229, 193, 88, 0.22) !important;
            outline: none !important;
        }}
        .bc-select option {{
            background-color: #141A22;
            color: #F8FAFC;
        }}
        input[type="date"]::-webkit-calendar-picker-indicator {{
            filter: invert(1) brightness(1.2);
            cursor: pointer;
        }}
        .bc-help {{
            display: block;
            margin-top: 6px;
            font-size: 0.78rem;
            color: var(--text-secondary);
        }}

        /* Slots */
        .bc-slots-box {{
            background: var(--bg-input);
            border: 1.5px solid var(--border-subtle);
            border-radius: 14px;
            padding: 14px;
            min-height: 74px;
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            align-items: center;
        }}
        .bc-slot-btn {{
            cursor: pointer;
            border: 1.5px solid var(--gold-border);
            color: var(--gold);
            background: rgba(229, 193, 88, 0.08);
            border-radius: 10px;
            padding: 9px 16px;
            font-weight: 700;
            font-size: 0.88rem;
            transition: all 0.15s ease;
        }}
        .bc-slot-btn:hover {{
            background: rgba(229, 193, 88, 0.2);
            border-color: var(--gold);
            color: #FFFFFF;
            transform: translateY(-1px);
        }}
        .bc-slot-btn.active {{
            background: var(--gold);
            color: #0B0F14;
            border-color: var(--gold);
            box-shadow: 0 4px 14px rgba(229, 193, 88, 0.32);
        }}

        /* Buttons */
        .bc-btn-gold {{
            background-color: var(--gold);
            color: #0B0F14;
            font-weight: 800;
            font-size: 0.94rem;
            border: none;
            border-radius: 12px;
            padding: 13px 22px;
            transition: all 0.18s ease;
        }}
        .bc-btn-gold:hover {{
            background-color: var(--gold-hover);
            color: #0B0F14;
            transform: translateY(-1px);
        }}
        .bc-btn-gold:disabled {{
            opacity: 0.6;
            transform: none;
        }}
        .bc-btn-success {{
            background-color: #10B981;
            color: #052E16;
            font-weight: 800;
            font-size: 0.94rem;
            border: none;
            border-radius: 12px;
            padding: 13px 22px;
        }}
        .bc-btn-success:hover {{
            background-color: #34D399;
            color: #052E16;
        }}
        .bc-btn-outline-gold {{
            background: transparent;
            color: var(--gold);
            border: 1.5px solid var(--gold-border);
            font-weight: 700;
            border-radius: 10px;
            padding: 9px 16px;
        }}
        .bc-btn-outline-gold:hover {{
            background: var(--gold);
            color: #0B0F14;
            border-color: var(--gold);
        }}
        .bc-btn-danger-soft {{
            background: var(--danger-bg);
            color: var(--danger-text);
            border: 1.5px solid var(--danger-border);
            font-weight: 700;
            border-radius: 10px;
            padding: 10px 16px;
        }}
        .bc-btn-danger-soft:hover {{
            background: #DC2626;
            color: #FFFFFF;
            border-color: #DC2626;
        }}

        /* Alerts */
        .bc-alert {{
            display: none;
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 1.25rem;
            font-size: 0.9rem;
            font-weight: 600;
            line-height: 1.5;
        }}
        .bc-alert-danger {{
            background: var(--danger-bg);
            border: 1px solid var(--danger-border);
            color: #FEE2E2;
        }}
        .bc-alert-success {{
            background: var(--success-bg);
            border: 1px solid var(--success-border);
            color: #D1FAE5;
        }}

        /* Summary Panel */
        .bc-summary-row {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 12px;
            padding: 10px 0;
            border-bottom: 1px solid var(--border-subtle);
            font-size: 0.9rem;
        }}
        .bc-summary-row:last-of-type {{ border-bottom: none; }}
        .bc-summary-label {{ color: var(--text-secondary); }}
        .bc-summary-val {{ color: #FFFFFF; font-weight: 700; text-align: right; }}
        .bc-total-box {{
            background: var(--bg-input);
            border: 1px solid var(--gold-border);
            border-radius: 14px;
            padding: 14px 16px;
            margin-top: 12px;
        }}
        .bc-timer-bar {{
            background: rgba(239, 68, 68, 0.14);
            border: 1.5px solid rgba(239, 68, 68, 0.55);
            border-radius: 14px;
            padding: 14px 16px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            margin-bottom: 1rem;
        }}
        .bc-timer-chip {{
            background: #DC2626;
            color: #FFFFFF;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
            font-weight: 800;
            font-size: 1rem;
            padding: 6px 14px;
            border-radius: 10px;
            letter-spacing: 0.04em;
        }}

        /* Semantic Pills */
        .bc-pill {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
            border: 1px solid transparent;
        }}
        .bc-pill-success {{ background: var(--success-bg); color: var(--success-text); border-color: var(--success-border); }}
        .bc-pill-danger {{ background: var(--danger-bg); color: var(--danger-text); border-color: var(--danger-border); }}
        .bc-pill-warning {{ background: var(--warning-bg); color: var(--warning-text); border-color: var(--warning-border); }}
        .bc-pill-info {{ background: var(--info-bg); color: var(--info-text); border-color: var(--info-border); }}
        .bc-pill-neutral {{ background: #26303E; color: #E2E8F0; border-color: #3E4C60; }}

        /* Branch cards */
        .bc-branch-card {{
            background: var(--bg-surface-2);
            border: 1px solid var(--border-subtle);
            border-radius: 16px;
            padding: 1.35rem;
            transition: border-color 0.2s ease, transform 0.2s ease;
        }}
        .bc-branch-card:hover {{
            border-color: var(--gold-border);
            transform: translateY(-2px);
        }}
        .bc-branch-title {{
            color: var(--gold);
            font-weight: 800;
            font-size: 1.05rem;
        }}
        .bc-code-chip {{
            background: var(--bg-input);
            border: 1px solid var(--border-strong);
            color: #E2E8F0;
            font-family: ui-monospace, monospace;
            font-size: 0.74rem;
            font-weight: 700;
            padding: 4px 9px;
            border-radius: 8px;
        }}
        .bc-meta-grid {{
            display: grid;
            gap: 8px;
            background: var(--bg-input);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 12px;
        }}
        .bc-meta-item {{
            display: flex;
            justify-content: space-between;
            gap: 8px;
            font-size: 0.82rem;
        }}
        .bc-meta-label {{ color: var(--text-helper); }}
        .bc-meta-val {{ color: #FFFFFF; font-weight: 700; text-align: right; }}

        /* Ticket detail table */
        .bc-detail-table {{
            width: 100%;
            border-collapse: collapse;
        }}
        .bc-detail-table td {{
            padding: 9px 4px;
            border-bottom: 1px solid var(--border-subtle);
            font-size: 0.9rem;
        }}
        .bc-detail-table td:first-child {{ color: var(--text-secondary); width: 38%; }}
        .bc-detail-table td:last-child {{ color: #FFFFFF; font-weight: 700; }}

        .bc-action-panel {{
            background: var(--bg-input);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 16px;
        }}
    </style>
</head>
<body>
    <!-- Top Navbar -->
    <nav class="bc-navbar py-3">
        <div class="container d-flex align-items-center justify-content-between gap-3">
            <a class="d-flex align-items-center gap-3 text-decoration-none" href="/portal">
                <img src="/brocode/logo" alt="{brand_name}" class="bc-logo-nav"/>
                <div>
                    <div class="bc-brand-title">{brand_name}</div>
                    <div class="bc-brand-sub">Portal Reservasi &amp; Layanan Pelanggan</div>
                </div>
            </a>
            <div class="d-flex align-items-center gap-2">
                <a href="/web/login" class="btn bc-btn-outline-gold btn-sm">
                    <i class="fa-solid fa-right-to-bracket me-1"></i>Login Staff / Odoo
                </a>
            </div>
        </div>
    </nav>

    <!-- Hero -->
    <section class="bc-hero">
        <div class="container">
            <div class="d-flex flex-column flex-md-row align-items-start align-items-md-center gap-4">
                <img src="/brocode/logo" alt="{brand_name}" class="bc-hero-logo d-none d-sm-block"/>
                <div>
                    <h1>Pesan Jadwal Cukur</h1>
                    <p class="bc-hero-lead">
                        Pilih cabang, paket grooming, kapster favorit, dan jam kunjungan.
                    </p>
                </div>
            </div>
        </div>
    </section>

    <!-- Main Container -->
    <main class="container py-4 pb-5">
        {announcement_html}

        <!-- Navigation Tabs -->
        <ul class="nav bc-tabs mb-4" id="portalTabs" role="tablist">
            <li class="nav-item" role="presentation">
                <button class="nav-link active" id="book-tab" data-bs-toggle="pill" data-bs-target="#book-pane" type="button" role="tab">
                    <i class="fa-solid fa-calendar-plus"></i>Pesan Jadwal
                </button>
            </li>
            <li class="nav-item" role="presentation">
                <button class="nav-link" id="manage-tab" data-bs-toggle="pill" data-bs-target="#manage-pane" type="button" role="tab">
                    <i class="fa-solid fa-ticket"></i>Cek / Reschedule / Batal
                </button>
            </li>
            <li class="nav-item" role="presentation">
                <button class="nav-link" id="profile-tab" data-bs-toggle="pill" data-bs-target="#profile-pane" type="button" role="tab">
                    <i class="fa-solid fa-user-check"></i>Profil &amp; Preferensi
                </button>
            </li>
            <li class="nav-item" role="presentation">
                <button class="nav-link" id="ops-tab" data-bs-toggle="pill" data-bs-target="#ops-pane" type="button" role="tab">
                    <i class="fa-solid fa-store"></i>Status Gerai Cabang
                </button>
            </li>
        </ul>

        <div class="tab-content" id="portalTabContent">
            <!-- TAB 1: BOOKING RESERVATION -->
            <div class="tab-pane fade show active" id="book-pane" role="tabpanel">
                <div class="row g-4 align-items-start">
                    <div class="col-lg-8">
                        <div class="bc-card">
                            <div class="bc-section-head">
                                <h4><i class="fa-solid fa-scissors bc-gold me-2"></i>Formulir Reservasi Layanan</h4>
                                <span class="bc-pill bc-pill-info"><i class="fa-regular fa-clock"></i> Minimal H-{min_advance_hours} Jam</span>
                            </div>

                            <div id="bookingAlert" class="bc-alert bc-alert-danger" role="alert" aria-live="polite"></div>
                            <div id="bookingSuccess" class="bc-alert bc-alert-success" role="status" aria-live="polite"></div>

                            <form id="reservationForm" onsubmit="return false;">
                                <div class="row g-3 mb-4">
                                    <div class="col-md-6">
                                        <label class="bc-step-label" for="selBranch">
                                            <span class="bc-step-num">1</span> Pilih Cabang Gerai
                                        </label>
                                        <select class="form-select bc-select" id="selBranch" required onchange="loadBarbers()">
                                            <option value="">-- Pilih Cabang --</option>
                                            {branch_options}
                                        </select>
                                    </div>
                                    <div class="col-md-6">
                                        <label class="bc-step-label" for="selService">
                                            <span class="bc-step-num">2</span> Paket Layanan
                                        </label>
                                        <select class="form-select bc-select" id="selService" required onchange="resetLockState(); updateSummary()">
                                            <option value="" data-price="0" data-duration="0" data-name="-">-- Pilih Paket Layanan --</option>
                                            {service_options}
                                        </select>
                                    </div>
                                </div>

                                <div class="row g-3 mb-4">
                                    <div class="col-md-6">
                                        <label class="bc-step-label" for="selBarber">
                                            <span class="bc-step-num">3</span> Pilih Kapster (Barber)
                                        </label>
                                        <select class="form-select bc-select" id="selBarber" required onchange="loadSlots()">
                                            <option value="">-- Pilih Cabang Terlebih Dahulu --</option>
                                        </select>
                                    </div>
                                    <div class="col-md-6">
                                        <label class="bc-step-label" for="targetDate">
                                            <span class="bc-step-num">4</span> Tanggal Kunjungan
                                        </label>
                                        <input type="date" class="form-control bc-input" id="targetDate" required onchange="loadSlots()">
                                    </div>
                                </div>

                                <div class="mb-4">
                                    <div class="d-flex justify-content-between align-items-center mb-2">
                                        <label class="bc-step-label mb-0">
                                            <span class="bc-step-num">5</span> Pilih Slot Jam Tersedia
                                        </label>
                                        <span class="small bc-text-secondary" id="slotCountLabel"></span>
                                    </div>
                                    <div id="slotsContainer" class="bc-slots-box">
                                        <span class="bc-text-secondary small"><i class="fa-regular fa-calendar me-2 bc-gold"></i>Pilih cabang, kapster, dan tanggal untuk melihat slot jam kosong.</span>
                                    </div>
                                    <input type="hidden" id="selectedTime" required>
                                </div>

                                <div class="pt-3 mb-4 bc-border-top">
                                    <div class="row g-3">
                                        <div class="col-md-6">
                                            <label class="bc-step-label" for="custName">
                                                <span class="bc-step-num">6</span> Nama Lengkap Pelanggan
                                            </label>
                                            <input type="text" class="form-control bc-input" id="custName" placeholder="Contoh: Dimas Prasetyo" oninput="resetLockState()" required>
                                        </div>
                                        <div class="col-md-6">
                                            <label class="bc-step-label" for="custPhone">
                                                <span class="bc-step-num">7</span> Nomor WhatsApp Aktif
                                            </label>
                                            <input type="tel" class="form-control bc-input" id="custPhone" placeholder="Contoh: 081234567890" oninput="resetLockState()" required>
                                            <span class="bc-help">Format Indonesia valid: 10–14 digit, diawali 08 atau 628.</span>
                                        </div>
                                    </div>
                                </div>

                                <div id="lockTimerRow" class="bc-timer-bar d-none">
                                    <div class="small bc-text-primary fw-semibold">
                                        <i class="fa-solid fa-lock bc-gold me-2"></i>
                                        Slot terkunci eksklusif untuk Anda. Selesaikan konfirmasi dalam:
                                    </div>
                                    <span class="bc-timer-chip" id="lockCountdown">{lock_minutes:02d}:00</span>
                                </div>

                                <div class="d-flex flex-wrap gap-3">
                                    <button type="button" class="btn bc-btn-gold flex-grow-1" id="btnLockSlot" onclick="lockSlot()">
                                        <i class="fa-solid fa-lock me-2"></i>Kunci Slot Waktu ({lock_minutes} Menit)
                                    </button>
                                    <button type="button" class="btn bc-btn-success flex-grow-1 d-none" id="btnConfirmBooking" onclick="confirmBooking()">
                                        <i class="fa-solid fa-circle-check me-2"></i>Konfirmasi Pemesanan Resmi
                                    </button>
                                </div>
                            </form>
                        </div>
                    </div>

                    <!-- Sticky Transaction Summary -->
                    <div class="col-lg-4">
                        <div class="bc-card bc-card-gold sticky-lg-top" style="top: 92px;">
                            <h5 class="fw-bold text-white mb-3">
                                <i class="fa-solid fa-receipt bc-gold me-2"></i>Ringkasan Pesanan
                            </h5>

                            <div class="bc-summary-row">
                                <span class="bc-summary-label">Cabang</span>
                                <span class="bc-summary-val" id="sumBranch">-</span>
                            </div>
                            <div class="bc-summary-row">
                                <span class="bc-summary-label">Kapster</span>
                                <span class="bc-summary-val" id="sumBarber">-</span>
                            </div>
                            <div class="bc-summary-row">
                                <span class="bc-summary-label">Layanan</span>
                                <span class="bc-summary-val" id="sumService">-</span>
                            </div>
                            <div class="bc-summary-row">
                                <span class="bc-summary-label">Jadwal</span>
                                <span class="bc-summary-val bc-gold font-monospace" id="sumTime">-</span>
                            </div>
                            <div class="bc-summary-row">
                                <span class="bc-summary-label">Status</span>
                                <span id="summaryStatus" class="bc-pill bc-pill-neutral">Belum Dipilih</span>
                            </div>
                            <div class="bc-summary-row">
                                <span class="bc-summary-label">Kode Booking</span>
                                <span id="summaryCode" class="bc-gold font-monospace fw-bold">-</span>
                            </div>

                            <div class="bc-total-box d-flex justify-content-between align-items-center">
                                <span class="bc-text-secondary fw-semibold">Estimasi Total</span>
                                <span class="fs-5 fw-extrabold bc-gold" id="summaryPrice">Rp0</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- TAB 2: MANAGE / RESCHEDULE / CANCEL -->
            <div class="tab-pane fade" id="manage-pane" role="tabpanel">
                <div class="row justify-content-center">
                    <div class="col-lg-8">
                        <div class="bc-card mb-4">
                            <div class="bc-section-head">
                                <h4><i class="fa-solid fa-magnifying-glass bc-gold me-2"></i>Lacak &amp; Kelola Reservasi</h4>
                                <span class="bc-pill bc-pill-info">FR-02 &amp; FR-03</span>
                            </div>

                            <div id="manageAlert" class="bc-alert bc-alert-danger" role="alert" aria-live="polite"></div>
                            <div id="manageSuccess" class="bc-alert bc-alert-success" role="status" aria-live="polite"></div>

                            <div class="row g-3 mb-3">
                                <div class="col-md-6">
                                    <label class="bc-step-label" for="searchCode">Kode Booking Resmi</label>
                                    <input type="text" class="form-control bc-input font-monospace" id="searchCode" placeholder="Contoh: BC-20261202-0001">
                                </div>
                                <div class="col-md-6">
                                    <label class="bc-step-label" for="searchPhone">Nomor WhatsApp Terdaftar</label>
                                    <input type="tel" class="form-control bc-input" id="searchPhone" placeholder="Contoh: 081234567890">
                                </div>
                            </div>
                            <button type="button" class="btn bc-btn-gold w-100" onclick="searchBooking()">
                                <i class="fa-solid fa-search me-2"></i>Cari Data Pemesanan
                            </button>
                        </div>

                        <div id="bookingResultCard" class="bc-card bc-card-gold d-none">
                            <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 pb-3 mb-3 bc-border-top" style="border-top:none; border-bottom:1px solid var(--border-subtle);">
                                <div>
                                    <div class="small bc-text-helper">Detail Reservasi</div>
                                    <h5 class="mb-0 fw-bold bc-gold font-monospace" id="resCardCode">-</h5>
                                </div>
                                <span class="bc-pill bc-pill-success" id="resCardStatus">Confirmed</span>
                            </div>

                            <table class="bc-detail-table mb-4">
                                <tr><td>Nama Pelanggan</td><td id="resCustName">-</td></tr>
                                <tr><td>Cabang Gerai</td><td id="resBranchName">-</td></tr>
                                <tr><td>Kapster</td><td id="resBarberName">-</td></tr>
                                <tr><td>Paket Layanan</td><td id="resServiceName">-</td></tr>
                                <tr><td>Jadwal Layanan</td><td id="resServiceTime" class="bc-gold font-monospace">-</td></tr>
                                <tr><td>Total Biaya</td><td id="resTotalAmount">-</td></tr>
                            </table>

                            <div class="row g-3">
                                <div class="col-md-7">
                                    <div class="bc-action-panel h-100">
                                        <h6 class="fw-bold bc-gold mb-2"><i class="fa-solid fa-arrows-rotate me-2"></i>Reschedule Jadwal (FR-02)</h6>
                                        <p class="small bc-text-secondary mb-3">Maksimal {max_reschedule}x perubahan, minimal H-{min_advance_hours} jam.</p>
                                        <div class="mb-3">
                                            <label class="small bc-text-secondary mb-1" for="rescheduleDate">Tanggal Baru</label>
                                            <input type="date" class="form-control bc-input form-control-sm" id="rescheduleDate" onchange="loadRescheduleSlots()">
                                        </div>
                                        <div class="mb-3">
                                            <div class="d-flex justify-content-between align-items-center mb-1">
                                                <label class="small bc-text-secondary mb-0">Pilih Slot Jam Tersedia (WIB)</label>
                                                <span class="small bc-text-secondary" id="rescheduleSlotCountLabel"></span>
                                            </div>
                                            <div id="rescheduleSlotsContainer" class="bc-slots-box">
                                                <span class="bc-text-secondary small"><i class="fa-regular fa-calendar me-2 bc-gold"></i>Pilih tanggal untuk melihat slot jam kosong.</span>
                                            </div>
                                            <input type="hidden" id="selectedRescheduleTime">
                                        </div>
                                        <button type="button" class="btn bc-btn-outline-gold w-100 btn-sm" onclick="rescheduleBooking()">
                                            Ajukan Jadwal Pengganti
                                        </button>
                                    </div>
                                </div>
                                <div class="col-md-5">
                                    <div class="bc-action-panel h-100 d-flex flex-column justify-content-between">
                                        <div>
                                            <h6 class="fw-bold mb-2" style="color: var(--danger-text);"><i class="fa-solid fa-ban me-2"></i>Batalkan Reservasi (FR-03)</h6>
                                            <p class="small bc-text-secondary mb-3">Slot yang dibatalkan akan langsung terbuka kembali.</p>
                                            <div class="mb-3">
                                                <label class="small bc-text-secondary mb-1" for="cancelReason">Alasan Pembatalan (Wajib)</label>
                                                <input type="text" class="form-control bc-input form-control-sm" id="cancelReason" placeholder="Contoh: Ada keperluan mendadak">
                                            </div>
                                        </div>
                                        <button type="button" class="btn bc-btn-danger-soft w-100 btn-sm" onclick="cancelBooking()">
                                            Batalkan Reservasi
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- TAB 3: PROFILE & STYLE PREFERENCES (FR-04) -->
            <div class="tab-pane fade" id="profile-pane" role="tabpanel">
                <div class="row justify-content-center">
                    <div class="col-lg-8">
                        <div class="bc-card mb-4">
                            <div class="bc-section-head">
                                <h4><i class="fa-solid fa-user-check bc-gold me-2"></i>Profil &amp; Preferensi Gaya Potongan</h4>
                                <span class="bc-pill bc-pill-info">FR-04</span>
                            </div>

                            <div id="profileAlert" class="bc-alert bc-alert-danger" role="alert" aria-live="polite"></div>
                            <div id="profileSuccess" class="bc-alert bc-alert-success" role="status" aria-live="polite"></div>

                            <div class="row g-3 mb-3">
                                <div class="col-md-6">
                                    <label class="bc-step-label" for="profileCode">Kode Booking Terdaftar</label>
                                    <input type="text" class="form-control bc-input font-monospace" id="profileCode" placeholder="Contoh: BC-20261202-0001">
                                </div>
                                <div class="col-md-6">
                                    <label class="bc-step-label" for="profilePhone">Nomor WhatsApp Terdaftar</label>
                                    <input type="tel" class="form-control bc-input" id="profilePhone" placeholder="Contoh: 081234567890">
                                </div>
                            </div>
                            <button type="button" class="btn bc-btn-gold w-100" onclick="loadCustomerProfile()">
                                <i class="fa-solid fa-search me-2"></i>Verifikasi &amp; Muat Profil
                            </button>
                        </div>

                        <div id="profileCard" class="bc-card bc-card-gold d-none">
                            <div class="d-flex justify-content-between align-items-center flex-wrap gap-3 pb-3 mb-4" style="border-bottom: 1px solid var(--border-subtle);">
                                <div>
                                    <h4 class="fw-bold text-white mb-1" id="profName">-</h4>
                                    <div class="small bc-text-secondary" id="profMeta">-</div>
                                </div>
                                <div class="text-center px-4 py-2 rounded-3" style="background: var(--gold-soft); border: 1px solid var(--gold-border);">
                                    <div class="fs-4 fw-extrabold bc-gold lh-1" id="profVisits">0</div>
                                    <div class="small bc-text-primary mt-1" style="font-size: 0.72rem;">Total Kunjungan</div>
                                </div>
                            </div>

                            <div class="mb-3">
                                <label class="bc-step-label" for="profBarber">Kapster Langganan Favorit</label>
                                <select class="form-select bc-select" id="profBarber">
                                    <option value="">-- Tidak ada preferensi khusus --</option>
                                    {barber_pref_options}
                                </select>
                            </div>
                            <div class="mb-4">
                                <label class="bc-step-label" for="profNotes">Catatan Gaya Rambut &amp; Produk Favorit</label>
                                <textarea rows="3" class="form-control bc-textarea" id="profNotes" placeholder="Contoh: Low Taper Fade 0.5mm, water-based pomade, kulit kepala sensitif..."></textarea>
                            </div>
                            <button type="button" class="btn bc-btn-gold" onclick="saveCustomerPreferences()">
                                <i class="fa-solid fa-floppy-disk me-2"></i>Simpan Preferensi
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            <!-- TAB 4: STORE READINESS STATUS -->
            <div class="tab-pane fade" id="ops-pane" role="tabpanel">
                <div class="bc-card">
                    <div class="bc-section-head">
                        <h4><i class="fa-solid fa-store bc-gold me-2"></i>Status Kesiapan Fisik Gerai Harian</h4>
                        <span class="bc-pill bc-pill-success">Live · FR-13 &amp; FR-16</span>
                    </div>
                    <div class="row g-4">
                        {branch_cards_rendered}
                    </div>
                </div>
            </div>
        </div>
    </main>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        let lockedReservation = null;
        let currentManagedReservation = null;
        let countdownInterval = null;

        function formatLocalDate(d) {{
            const y = d.getFullYear();
            const m = String(d.getMonth() + 1).padStart(2, '0');
            const day = String(d.getDate()).padStart(2, '0');
            return `${{y}}-${{m}}-${{day}}`;
        }}

        const nowLocal = new Date();
        const todayStr = formatLocalDate(nowLocal);
        document.getElementById('targetDate').value = todayStr;
        document.getElementById('targetDate').min = todayStr;
        const tomorrowDate = new Date(nowLocal.getFullYear(), nowLocal.getMonth(), nowLocal.getDate() + 1);
        const tomorrow = formatLocalDate(tomorrowDate);
        document.getElementById('rescheduleDate').value = tomorrow;
        document.getElementById('rescheduleDate').min = todayStr;

        function showMsg(errId, okId, type, text) {{
            const errEl = document.getElementById(errId);
            const okEl = document.getElementById(okId);
            errEl.style.display = 'none';
            okEl.style.display = 'none';
            if (!text) return;
            const target = type === 'success' ? okEl : errEl;
            target.innerHTML = (type === 'success'
                ? '<i class="fa-solid fa-circle-check me-2"></i>'
                : '<i class="fa-solid fa-triangle-exclamation me-2"></i>') + text;
            target.style.display = 'block';
        }}

        function resetLockState() {{
            if (!lockedReservation && document.getElementById('btnConfirmBooking').classList.contains('d-none')) {{
                return;
            }}
            clearInterval(countdownInterval);
            lockedReservation = null;
            document.getElementById('lockTimerRow').classList.add('d-none');
            document.getElementById('btnConfirmBooking').classList.add('d-none');
            document.getElementById('btnLockSlot').classList.remove('d-none');
            document.getElementById('summaryCode').innerText = '-';
            const st = document.getElementById('summaryStatus');
            if (document.getElementById('selectedTime').value) {{
                st.innerText = 'Slot Dipilih';
                st.className = 'bc-pill bc-pill-warning';
            }} else {{
                st.innerText = 'Belum Dipilih';
                st.className = 'bc-pill bc-pill-neutral';
            }}
        }}

        function bookAtBranch(branchId) {{
            resetLockState();
            const sel = document.getElementById('selBranch');
            sel.value = branchId;
            loadBarbers();
            const tabEl = document.getElementById('book-tab');
            bootstrap.Tab.getOrCreateInstance(tabEl).show();
            window.scrollTo({{ top: 0, behavior: 'smooth' }});
        }}

        function updateSummary() {{
            const brSel = document.getElementById('selBranch');
            const brOpt = brSel.options[brSel.selectedIndex];
            document.getElementById('sumBranch').innerText = brSel.value ? (brOpt.getAttribute('data-name') || brOpt.text) : '-';

            const bbSel = document.getElementById('selBarber');
            const bbOpt = bbSel.options[bbSel.selectedIndex];
            document.getElementById('sumBarber').innerText = bbSel.value ? bbOpt.text : '-';

            const svSel = document.getElementById('selService');
            const svOpt = svSel.options[svSel.selectedIndex];
            const price = parseFloat(svOpt?.getAttribute('data-price') || 0);
            document.getElementById('sumService').innerText = svSel.value ? (svOpt.getAttribute('data-name') || svOpt.text) : '-';
            document.getElementById('summaryPrice').innerText = 'Rp' + price.toLocaleString('id-ID');
        }}

        async function loadBarbers() {{
            resetLockState();
            updateSummary();
            const branchId = document.getElementById('selBranch').value;
            const selBarber = document.getElementById('selBarber');
            const container = document.getElementById('slotsContainer');
            document.getElementById('selectedTime').value = '';
            document.getElementById('sumTime').innerText = '-';
            document.getElementById('slotCountLabel').innerText = '';

            if (!branchId) {{
                selBarber.innerHTML = '<option value="">-- Pilih Cabang Terlebih Dahulu --</option>';
                container.innerHTML = '<span class="bc-text-secondary small">Pilih cabang, kapster, dan tanggal untuk melihat slot jam kosong.</span>';
                return;
            }}
            selBarber.innerHTML = '<option value="">Memuat daftar kapster...</option>';
            try {{
                const res = await fetch(`/api/v1/catalog/barbers?branch_id=${{branchId}}`);
                const data = await res.json();
                if (data.status === 'success' && data.data.length > 0) {{
                    selBarber.innerHTML = '<option value="">-- Pilih Kapster --</option>' +
                        data.data.map(b => `<option value="${{b.id}}">${{b.name}} (${{b.specialization}})</option>`).join('');
                }} else {{
                    selBarber.innerHTML = '<option value="">Belum ada kapster aktif di cabang ini</option>';
                }}
            }} catch (err) {{
                selBarber.innerHTML = '<option value="">Gagal memuat kapster</option>';
            }}
        }}

        async function loadSlots() {{
            resetLockState();
            updateSummary();
            const barberId = document.getElementById('selBarber').value;
            const targetDate = document.getElementById('targetDate').value;
            const container = document.getElementById('slotsContainer');
            const countLabel = document.getElementById('slotCountLabel');
            document.getElementById('selectedTime').value = '';
            document.getElementById('sumTime').innerText = '-';

            if (!barberId || !targetDate) {{
                countLabel.innerText = '';
                return;
            }}

            container.innerHTML = '<span class="bc-text-secondary small"><i class="fa-solid fa-spinner fa-spin me-2 bc-gold"></i>Memeriksa slot tersedia...</span>';
            try {{
                const res = await fetch(`/api/v1/catalog/slots?barber_id=${{barberId}}&date=${{targetDate}}`);
                const data = await res.json();
                if (data.status === 'success' && data.data.length > 0) {{
                    countLabel.innerText = `${{data.data.length}} slot tersedia`;
                    container.innerHTML = data.data.map(s =>
                        `<button type="button" class="bc-slot-btn" aria-pressed="false" aria-label="Pilih slot pukul ${{s.time}} WIB" onclick="selectSlot(this, '${{s.datetime}}', '${{s.time}}')">${{s.time}} WIB</button>`
                    ).join('');
                }} else {{
                    countLabel.innerText = '0 slot';
                    container.innerHTML = '<span class="small" style="color: var(--warning-text);"><i class="fa-solid fa-circle-info me-2"></i>Tidak ada jadwal shift tersedia pada tanggal ini. Coba pilih tanggal hari ini atau kapster lain.</span>';
                }}
            }} catch (err) {{
                container.innerHTML = '<span class="small" style="color: var(--danger-text);">Gagal memuat slot waktu dari server.</span>';
            }}
        }}

        function selectSlot(el, datetimeStr, timeStr) {{
            resetLockState();
            document.querySelectorAll('#slotsContainer .bc-slot-btn').forEach(p => {{
                p.classList.remove('active');
                p.setAttribute('aria-pressed', 'false');
            }});
            el.classList.add('active');
            el.setAttribute('aria-pressed', 'true');
            document.getElementById('selectedTime').value = datetimeStr;
            document.getElementById('sumTime').innerText = `${{document.getElementById('targetDate').value}} · ${{timeStr}} WIB`;
            const st = document.getElementById('summaryStatus');
            st.innerText = 'Slot Dipilih';
            st.className = 'bc-pill bc-pill-warning';
        }}

        async function loadRescheduleSlots() {{
            const container = document.getElementById('rescheduleSlotsContainer');
            const countLabel = document.getElementById('rescheduleSlotCountLabel');
            const targetDate = document.getElementById('rescheduleDate').value;
            document.getElementById('selectedRescheduleTime').value = '';

            if (!currentManagedReservation || !currentManagedReservation.barber_id || !targetDate) {{
                countLabel.innerText = '';
                container.innerHTML = '<span class="bc-text-secondary small"><i class="fa-regular fa-calendar me-2 bc-gold"></i>Pilih tanggal untuk melihat slot jam kosong.</span>';
                return;
            }}

            container.innerHTML = '<span class="bc-text-secondary small"><i class="fa-solid fa-spinner fa-spin me-2 bc-gold"></i>Memeriksa slot tersedia...</span>';
            try {{
                const res = await fetch(`/api/v1/catalog/slots?barber_id=${{currentManagedReservation.barber_id}}&date=${{targetDate}}`);
                const data = await res.json();
                if (data.status === 'success' && data.data.length > 0) {{
                    countLabel.innerText = `${{data.data.length}} slot tersedia`;
                    container.innerHTML = data.data.map(s =>
                        `<button type="button" class="bc-slot-btn" aria-pressed="false" aria-label="Pilih slot reschedule pukul ${{s.time}} WIB" onclick="selectRescheduleSlot(this, '${{s.datetime}}', '${{s.time}}')">${{s.time}} WIB</button>`
                    ).join('');
                }} else {{
                    countLabel.innerText = '0 slot';
                    container.innerHTML = '<span class="small" style="color: var(--warning-text);"><i class="fa-solid fa-circle-info me-2"></i>Tidak ada jadwal shift tersedia pada tanggal ini. Coba pilih tanggal lain.</span>';
                }}
            }} catch (err) {{
                countLabel.innerText = '';
                container.innerHTML = '<span class="small" style="color: var(--danger-text);">Gagal memuat slot waktu dari server.</span>';
            }}
        }}

        function selectRescheduleSlot(el, datetimeStr, timeStr) {{
            document.querySelectorAll('#rescheduleSlotsContainer .bc-slot-btn').forEach(p => {{
                p.classList.remove('active');
                p.setAttribute('aria-pressed', 'false');
            }});
            el.classList.add('active');
            el.setAttribute('aria-pressed', 'true');
            document.getElementById('selectedRescheduleTime').value = datetimeStr;
        }}

        async function lockSlot() {{
            showMsg('bookingAlert', 'bookingSuccess', '', '');
            const btn = document.getElementById('btnLockSlot');
            const payload = {{
                branch_id: document.getElementById('selBranch').value,
                service_id: document.getElementById('selService').value,
                barber_id: document.getElementById('selBarber').value,
                service_time: document.getElementById('selectedTime').value,
                customer_name: document.getElementById('custName').value.trim(),
                phone_number: document.getElementById('custPhone').value.trim()
            }};

            if (!payload.branch_id || !payload.service_id || !payload.barber_id || !payload.service_time || !payload.customer_name || !payload.phone_number) {{
                showMsg('bookingAlert', 'bookingSuccess', 'error', 'Mohon lengkapi cabang, paket layanan, kapster, slot jam, nama lengkap, dan nomor WhatsApp.');
                return;
            }}

            btn.disabled = true;
            btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin me-2"></i>Mengunci Slot...';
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
                    const st = document.getElementById('summaryStatus');
                    st.innerText = 'Locked ({lock_minutes} mnt)';
                    st.className = 'bc-pill bc-pill-danger';

                    btn.classList.add('d-none');
                    document.getElementById('btnConfirmBooking').classList.remove('d-none');
                    document.getElementById('lockTimerRow').classList.remove('d-none');
                    startCountdown({lock_seconds});
                }} else {{
                    showMsg('bookingAlert', 'bookingSuccess', 'error', result.message || 'Gagal mengunci slot waktu.');
                }}
            }} catch (err) {{
                showMsg('bookingAlert', 'bookingSuccess', 'error', 'Terjadi gangguan koneksi ke server.');
            }} finally {{
                btn.disabled = false;
                btn.innerHTML = '<i class="fa-solid fa-lock me-2"></i>Kunci Slot Waktu ({lock_minutes} Menit)';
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
                    lockedReservation = null;
                    document.getElementById('btnConfirmBooking').classList.add('d-none');
                    document.getElementById('btnLockSlot').classList.remove('d-none');
                    showMsg('bookingAlert', 'bookingSuccess', 'error', 'Sesi penguncian slot telah berakhir ({lock_minutes} menit). Silakan pilih dan kunci ulang slot waktu.');
                }} else {{
                    const m = Math.floor(remaining / 60);
                    const s = remaining % 60;
                    timerEl.innerText = `${{m < 10 ? '0' : ''}}${{m}}:${{s < 10 ? '0' : ''}}${{s}}`;
                }}
            }}, 1000);
        }}

        async function confirmBooking() {{
            if (!lockedReservation) return;
            const btn = document.getElementById('btnConfirmBooking');
            btn.disabled = true;
            btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin me-2"></i>Mengonfirmasi...';
            try {{
                const confirmedPhone = lockedReservation.phone_number || document.getElementById('custPhone').value.trim();
                const res = await fetch('/api/v1/reservations/confirm', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{
                        booking_code: lockedReservation.booking_code,
                        phone_number: confirmedPhone
                    }})
                }});
                const result = await res.json();
                if (result.status === 'success') {{
                    clearInterval(countdownInterval);
                    lockedReservation = null;
                    document.getElementById('lockTimerRow').classList.add('d-none');
                    btn.classList.add('d-none');
                    document.getElementById('btnLockSlot').classList.remove('d-none');
                    const st = document.getElementById('summaryStatus');
                    st.innerText = 'Confirmed';
                    st.className = 'bc-pill bc-pill-success';
                    document.getElementById('searchCode').value = result.data.booking_code;
                    document.getElementById('searchPhone').value = confirmedPhone;
                    document.getElementById('profileCode').value = result.data.booking_code;
                    document.getElementById('profilePhone').value = confirmedPhone;
                    document.getElementById('bookingResultCard').classList.add('d-none');
                    document.getElementById('profileCard').classList.add('d-none');
                    currentManagedReservation = null;
                    showMsg(
                        'bookingAlert',
                        'bookingSuccess',
                        'success',
                        `Pemesanan Resmi Terkonfirmasi atas nama <strong>${{result.data.customer_name}}</strong>! Kode Booking Anda: <strong class="font-monospace">${{result.data.booking_code}}</strong>. Simpan kode ini untuk reschedule atau pembatalan.`
                    );
                    await loadSlots();
                }} else {{
                    showMsg('bookingAlert', 'bookingSuccess', 'error', result.message || 'Konfirmasi gagal.');
                }}
            }} catch (err) {{
                showMsg('bookingAlert', 'bookingSuccess', 'error', 'Gagal mengonfirmasi pemesanan ke server.');
            }} finally {{
                btn.disabled = false;
                btn.innerHTML = '<i class="fa-solid fa-circle-check me-2"></i>Konfirmasi Pemesanan Resmi';
            }}
        }}

        async function searchBooking(preserveMessage = false) {{
            if (!preserveMessage) {{
                showMsg('manageAlert', 'manageSuccess', '', '');
            }}
            const code = document.getElementById('searchCode').value.trim();
            const phone = document.getElementById('searchPhone').value.trim();
            if (!code || !phone) {{
                showMsg('manageAlert', 'manageSuccess', 'error', 'Mohon isi Kode Booking dan Nomor WhatsApp terdaftar.');
                return;
            }}
            try {{
                const res = await fetch(`/api/v1/reservations/search?booking_code=${{encodeURIComponent(code)}}&phone_number=${{encodeURIComponent(phone)}}`);
                const result = await res.json();
                if (result.status === 'success') {{
                    const d = result.data;
                    currentManagedReservation = d;
                    document.getElementById('resCardCode').innerText = d.booking_code;
                    document.getElementById('resCustName').innerText = d.customer_name;
                    document.getElementById('resBranchName').innerText = d.branch_name;
                    document.getElementById('resBarberName').innerText = d.barber_name;
                    document.getElementById('resServiceName').innerText = d.service_name;
                    document.getElementById('resServiceTime').innerText = d.service_time ? `${{d.service_time}} WIB` : '-';
                    document.getElementById('resTotalAmount').innerText = 'Rp' + parseFloat(d.total_price).toLocaleString('id-ID');
                    const stEl = document.getElementById('resCardStatus');
                    stEl.innerText = d.status;
                    let pillClass = 'bc-pill-success';
                    if (d.status === 'Cancelled' || d.status === 'NoShow') {{
                        pillClass = 'bc-pill-danger';
                    }} else if (d.status === 'Rescheduled') {{
                        pillClass = 'bc-pill-info';
                    }} else if (d.status === 'Locked' || d.status === 'InService') {{
                        pillClass = 'bc-pill-warning';
                    }}
                    stEl.className = 'bc-pill ' + pillClass;
                    document.getElementById('bookingResultCard').classList.remove('d-none');
                    await loadRescheduleSlots();
                }} else {{
                    currentManagedReservation = null;
                    document.getElementById('bookingResultCard').classList.add('d-none');
                    showMsg('manageAlert', 'manageSuccess', 'error', result.message || 'Data pemesanan tidak ditemukan.');
                }}
            }} catch (err) {{
                showMsg('manageAlert', 'manageSuccess', 'error', 'Gagal menghubungi server.');
            }}
        }}

        async function rescheduleBooking() {{
            showMsg('manageAlert', 'manageSuccess', '', '');
            const code = document.getElementById('searchCode').value.trim();
            const phone = document.getElementById('searchPhone').value.trim();
            const selectedDateTime = document.getElementById('selectedRescheduleTime').value;
            if (!selectedDateTime) {{
                showMsg('manageAlert', 'manageSuccess', 'error', 'Pilih tanggal dan slot jam pengganti yang tersedia terlebih dahulu.');
                return;
            }}
            try {{
                const res = await fetch('/api/v1/reservations/reschedule', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{booking_code: code, phone_number: phone, new_service_time: selectedDateTime}})
                }});
                const result = await res.json();
                if (result.status === 'success') {{
                    showMsg('manageAlert', 'manageSuccess', 'success', result.message);
                    await searchBooking(true);
                }} else {{
                    showMsg('manageAlert', 'manageSuccess', 'error', result.message);
                }}
            }} catch (err) {{
                showMsg('manageAlert', 'manageSuccess', 'error', 'Gagal memproses reschedule.');
            }}
        }}

        async function cancelBooking() {{
            showMsg('manageAlert', 'manageSuccess', '', '');
            const code = document.getElementById('searchCode').value.trim();
            const phone = document.getElementById('searchPhone').value.trim();
            const reason = document.getElementById('cancelReason').value.trim();
            if (!reason) {{
                showMsg('manageAlert', 'manageSuccess', 'error', 'Alasan pembatalan wajib diisi (FR-03).');
                return;
            }}
            try {{
                const res = await fetch('/api/v1/reservations/cancel', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{booking_code: code, phone_number: phone, cancellation_reason: reason}})
                }});
                const result = await res.json();
                if (result.status === 'success') {{
                    showMsg('manageAlert', 'manageSuccess', 'success', result.message);
                    await searchBooking(true);
                }} else {{
                    showMsg('manageAlert', 'manageSuccess', 'error', result.message);
                }}
            }} catch (err) {{
                showMsg('manageAlert', 'manageSuccess', 'error', 'Gagal membatalkan reservasi.');
            }}
        }}

        async function loadCustomerProfile() {{
            showMsg('profileAlert', 'profileSuccess', '', '');
            const code = document.getElementById('profileCode').value.trim();
            const phone = document.getElementById('profilePhone').value.trim();
            if (!code || !phone) {{
                showMsg('profileAlert', 'profileSuccess', 'error', 'Masukkan Kode Booking dan Nomor WhatsApp terdaftar untuk verifikasi profil.');
                return;
            }}
            try {{
                const res = await fetch(`/api/v1/customers/profile?phone_number=${{encodeURIComponent(phone)}}&booking_code=${{encodeURIComponent(code)}}`);
                const result = await res.json();
                if (result.status === 'success') {{
                    const p = result.data;
                    document.getElementById('profName').innerText = p.name;
                    document.getElementById('profMeta').innerText = `${{p.phone_number}} · ${{p.email || 'Tanpa email'}}`;
                    document.getElementById('profVisits').innerText = p.total_visits;
                    document.getElementById('profBarber').value = p.preferred_barber_id || '';
                    document.getElementById('profNotes').value = p.style_preferences || '';
                    document.getElementById('profileCard').classList.remove('d-none');
                }} else {{
                    document.getElementById('profileCard').classList.add('d-none');
                    showMsg('profileAlert', 'profileSuccess', 'error', result.message || 'Profil pelanggan tidak ditemukan.');
                }}
            }} catch (err) {{
                showMsg('profileAlert', 'profileSuccess', 'error', 'Gagal mengambil profil pelanggan.');
            }}
        }}

        async function saveCustomerPreferences() {{
            showMsg('profileAlert', 'profileSuccess', '', '');
            const code = document.getElementById('profileCode').value.trim();
            const phone = document.getElementById('profilePhone').value.trim();
            const notes = document.getElementById('profNotes').value.trim();
            const barberId = document.getElementById('profBarber').value;
            if (!code || !phone || !notes) {{
                showMsg('profileAlert', 'profileSuccess', 'error', 'Kode Booking, Nomor WhatsApp, dan catatan gaya rambut tidak boleh kosong.');
                return;
            }}
            try {{
                const res = await fetch('/api/v1/customers/preferences', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/json'}},
                    body: JSON.stringify({{
                        booking_code: code,
                        phone_number: phone,
                        style_preferences: notes,
                        preferred_barber_id: barberId ? Number(barberId) : null
                    }})
                }});
                const result = await res.json();
                if (result.status === 'success') {{
                    showMsg('profileAlert', 'profileSuccess', 'success', 'Preferensi gaya rambut & kapster favorit berhasil disimpan.');
                }} else {{
                    showMsg('profileAlert', 'profileSuccess', 'error', result.message);
                }}
            }} catch (err) {{
                showMsg('profileAlert', 'profileSuccess', 'error', 'Gagal menyimpan preferensi.');
            }}
        }}
    </script>
</body>
</html>
"""
        return request.make_response(html_content, [('Content-Type', 'text/html; charset=utf-8')])

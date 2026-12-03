CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

DROP TRIGGER IF EXISTS trg_brocode_audit_log_immutability ON brocode_audit_log CASCADE;
DROP FUNCTION IF EXISTS brocode_prevent_audit_log_mutation CASCADE;

DROP TABLE IF EXISTS brocode_audit_log CASCADE;
DROP TABLE IF EXISTS brocode_action_item CASCADE;
DROP TABLE IF EXISTS brocode_meeting_agenda CASCADE;
DROP TABLE IF EXISTS brocode_store_readiness CASCADE;
DROP TABLE IF EXISTS brocode_expense_claim CASCADE;
DROP TABLE IF EXISTS brocode_procurement_line CASCADE;
DROP TABLE IF EXISTS brocode_procurement_po CASCADE;
DROP TABLE IF EXISTS brocode_inventory_item CASCADE;
DROP TABLE IF EXISTS brocode_reservation CASCADE;
DROP TABLE IF EXISTS brocode_barber_schedule CASCADE;
DROP TABLE IF EXISTS brocode_barber CASCADE;
DROP TABLE IF EXISTS brocode_service CASCADE;
DROP TABLE IF EXISTS brocode_customer CASCADE;
DROP TABLE IF EXISTS res_users CASCADE;
DROP TABLE IF EXISTS brocode_branch CASCADE;

CREATE TABLE brocode_branch (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    code VARCHAR(50) NOT NULL UNIQUE,
    address TEXT NOT NULL,
    phone_number VARCHAR(50) NOT NULL,
    seating_capacity INT NOT NULL DEFAULT 4,
    min_barber_quota INT NOT NULL DEFAULT 4,
    operating_hours VARCHAR(100) NOT NULL DEFAULT '10:00 - 21:00 WIB',
    petty_cash_balance NUMERIC(15, 2) NOT NULL DEFAULT 1500000.00,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE res_users (
    id SERIAL PRIMARY KEY,
    user_code VARCHAR(50) UNIQUE,
    name VARCHAR(255) NOT NULL,
    login VARCHAR(255) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL DEFAULT 'brocode123',
    email VARCHAR(255),
    role VARCHAR(50) NOT NULL DEFAULT 'barber',
    branch_id INT REFERENCES brocode_branch(id) ON DELETE SET NULL,
    failed_login_attempts INT NOT NULL DEFAULT 0,
    is_locked BOOLEAN NOT NULL DEFAULT FALSE,
    lock_until TIMESTAMP,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE brocode_customer (
    id SERIAL PRIMARY KEY,
    customer_code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    phone_number VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(255),
    preferred_barber_id INT,
    preferred_branch_id INT REFERENCES brocode_branch(id) ON DELETE SET NULL,
    style_preferences TEXT,
    total_visits INT NOT NULL DEFAULT 0,
    registered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE brocode_service (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    duration_minutes INT NOT NULL DEFAULT 45,
    price NUMERIC(12, 2) NOT NULL DEFAULT 50000.00,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE brocode_barber (
    id SERIAL PRIMARY KEY,
    barber_code VARCHAR(50) NOT NULL UNIQUE,
    user_id INT REFERENCES res_users(id) ON DELETE SET NULL,
    name VARCHAR(255) NOT NULL,
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE RESTRICT,
    specialization VARCHAR(100) NOT NULL DEFAULT 'Classic & Fade Cut',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE brocode_customer 
ADD CONSTRAINT fk_brocode_customer_preferred_barber 
FOREIGN KEY (preferred_barber_id) REFERENCES brocode_barber(id) ON DELETE SET NULL;

CREATE TABLE brocode_barber_schedule (
    id SERIAL PRIMARY KEY,
    barber_id INT NOT NULL REFERENCES brocode_barber(id) ON DELETE CASCADE,
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE CASCADE,
    schedule_date DATE NOT NULL,
    start_time NUMERIC(4, 2) NOT NULL,
    end_time NUMERIC(4, 2) NOT NULL,
    availability_status VARCHAR(50) NOT NULL DEFAULT 'available',
    absence_reason TEXT,
    medical_proof_file VARCHAR(255),
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_barber_schedule_time_check CHECK (start_time < end_time AND start_time >= 0.0 AND end_time <= 24.0),
    CONSTRAINT brocode_barber_schedule_unique UNIQUE (barber_id, schedule_date, start_time, end_time)
);

CREATE TABLE brocode_reservation (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    customer_id INT NOT NULL REFERENCES brocode_customer(id) ON DELETE RESTRICT,
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE RESTRICT,
    barber_id INT NOT NULL REFERENCES brocode_barber(id) ON DELETE RESTRICT,
    service_id INT NOT NULL REFERENCES brocode_service(id) ON DELETE RESTRICT,
    service_time TIMESTAMP NOT NULL,
    service_end_time TIMESTAMP,
    total_price NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    reservation_status VARCHAR(50) NOT NULL DEFAULT 'SelectingSlot',
    cancellation_reason TEXT,
    reschedule_count INT NOT NULL DEFAULT 0,
    locked_at TIMESTAMP,
    is_impacted BOOLEAN NOT NULL DEFAULT FALSE,
    impact_reason TEXT,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_reservation_price_positive CHECK (total_price >= 0),
    CONSTRAINT brocode_reservation_reschedule_limit CHECK (reschedule_count <= 2)
);

CREATE UNIQUE INDEX brocode_reservation_barber_time_active_idx 
ON brocode_reservation (barber_id, service_time) 
WHERE reservation_status IN ('Locked', 'Confirmed', 'Rescheduled', 'InService');

CREATE TABLE brocode_inventory_item (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL DEFAULT 'hair_care',
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE CASCADE,
    current_stock INT NOT NULL DEFAULT 0,
    minimum_threshold INT NOT NULL DEFAULT 5,
    unit_price NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    unit_of_measure VARCHAR(50) NOT NULL DEFAULT 'pcs',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_inventory_stock_non_negative CHECK (current_stock >= 0)
);

CREATE TABLE brocode_procurement_po (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE RESTRICT,
    vendor_id VARCHAR(50),
    vendor_name VARCHAR(255),
    month_period VARCHAR(10) NOT NULL,
    total_budget NUMERIC(15, 2) NOT NULL DEFAULT 0.00,
    po_status VARCHAR(50) NOT NULL DEFAULT 'DraftRequest',
    is_urgent BOOLEAN NOT NULL DEFAULT FALSE,
    submission_date DATE NOT NULL DEFAULT CURRENT_DATE,
    rejection_reason TEXT,
    goods_receipt_number VARCHAR(100),
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_procurement_budget_positive CHECK (total_budget >= 0)
);

CREATE TABLE brocode_procurement_line (
    id SERIAL PRIMARY KEY,
    po_id INT NOT NULL REFERENCES brocode_procurement_po(id) ON DELETE CASCADE,
    inventory_item_id INT REFERENCES brocode_inventory_item(id) ON DELETE SET NULL,
    item_name VARCHAR(255) NOT NULL,
    quantity INT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    received_quantity INT NOT NULL DEFAULT 0,
    subtotal NUMERIC(15, 2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_procurement_line_qty_positive CHECK (quantity > 0),
    CONSTRAINT brocode_procurement_line_price_non_negative CHECK (unit_price >= 0)
);

CREATE TABLE brocode_expense_claim (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE RESTRICT,
    submitted_by_id INT REFERENCES res_users(id) ON DELETE SET NULL,
    category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    approved_amount NUMERIC(12, 2),
    audited_by INT REFERENCES res_users(id) ON DELETE SET NULL,
    receipt_image BYTEA,
    receipt_filename VARCHAR(255),
    transfer_proof BYTEA,
    transfer_proof_filename VARCHAR(255),
    claim_status VARCHAR(50) NOT NULL DEFAULT 'ExpenseDraft',
    audit_notes TEXT,
    revision_notes TEXT,
    reimbursed_at TIMESTAMP,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_expense_claim_amount_positive CHECK (amount > 0)
);

CREATE TABLE brocode_store_readiness (
    id SERIAL PRIMARY KEY,
    branch_id INT NOT NULL REFERENCES brocode_branch(id) ON DELETE RESTRICT,
    staff_user_id INT REFERENCES res_users(id) ON DELETE SET NULL,
    record_date DATE NOT NULL,
    opening_time NUMERIC(4, 2) NOT NULL DEFAULT 9.50,
    closing_time NUMERIC(4, 2) NOT NULL DEFAULT 21.00,
    opening_status VARCHAR(50) NOT NULL DEFAULT 'PreOpening',
    closing_status VARCHAR(50) NOT NULL DEFAULT 'Closing',
    checklist_cleanliness BOOLEAN NOT NULL DEFAULT FALSE,
    checklist_sterilization BOOLEAN NOT NULL DEFAULT FALSE,
    checklist_cash_register BOOLEAN NOT NULL DEFAULT FALSE,
    checklist_ac_lights BOOLEAN NOT NULL DEFAULT FALSE,
    checklist_towels BOOLEAN NOT NULL DEFAULT FALSE,
    checklist_pos_reconciled BOOLEAN NOT NULL DEFAULT FALSE,
    opening_punctuality VARCHAR(30) DEFAULT 'OnTime',
    checklist_data_json TEXT,
    facility_notes TEXT,
    overtime_notes TEXT,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT brocode_store_readiness_branch_date_unique UNIQUE (branch_id, record_date)
);

CREATE TABLE brocode_meeting_agenda (
    id SERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    meeting_date DATE NOT NULL,
    meeting_time VARCHAR(50) DEFAULT '19:00 - 21:00 WIB',
    location VARCHAR(255) DEFAULT 'Ruang Rapat Kantor Pusat Brocode / Google Meet',
    chaired_by INT REFERENCES res_users(id) ON DELETE SET NULL,
    attendees TEXT NOT NULL,
    summary TEXT NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'scheduled',
    locked_at TIMESTAMP,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE brocode_action_item (
    id SERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    meeting_id INT NOT NULL REFERENCES brocode_meeting_agenda(id) ON DELETE CASCADE,
    task_description TEXT NOT NULL,
    assigned_to INT NOT NULL REFERENCES res_users(id) ON DELETE RESTRICT,
    deadline DATE NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',
    progress_percent INT NOT NULL DEFAULT 0,
    status VARCHAR(50) NOT NULL DEFAULT 'Assigned',
    completion_proof BYTEA,
    completion_proof_filename VARCHAR(255),
    completion_notes TEXT,
    evaluation_notes TEXT,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    write_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE brocode_audit_log (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    user_id INT REFERENCES res_users(id) ON DELETE SET NULL,
    user_name VARCHAR(255) NOT NULL DEFAULT 'System',
    user_role VARCHAR(50),
    ip_address VARCHAR(45) NOT NULL DEFAULT '127.0.0.1',
    action_type VARCHAR(100) NOT NULL,
    model_name VARCHAR(100) NOT NULL,
    record_ref VARCHAR(100) NOT NULL,
    res_id INT,
    details TEXT,
    old_value TEXT,
    new_value TEXT,
    branch_id INT REFERENCES brocode_branch(id) ON DELETE SET NULL,
    create_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE OR REPLACE FUNCTION brocode_prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Integritas Keamanan: Jejak audit bersifat permanen dan tidak dapat diubah atau dihapus oleh siapapun';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_brocode_audit_log_immutability
BEFORE UPDATE OR DELETE ON brocode_audit_log
FOR EACH ROW EXECUTE FUNCTION brocode_prevent_audit_log_mutation();

-- Schéma initial multi-salons (Multi-Tenant) pour BelleCaisse
-- Compatible SQLite (démarrage rapide PythonAnywhere) et PostgreSQL

CREATE TABLE IF NOT EXISTS salons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT DEFAULT 'Abidjan',
    district TEXT DEFAULT 'Angré 8e Tranche',
    currency TEXT DEFAULT 'XOF',
    plan_code TEXT DEFAULT 'pro_equipe',
    subscription_status TEXT DEFAULT 'trial', -- trial | active | suspended
    trial_ends_at TEXT,
    subscription_expires_at TEXT,
    demo_mode INTEGER DEFAULT 1, -- 1 = données démo, 0 = vierge
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER,
    full_name TEXT NOT NULL,
    phone_or_email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL, -- super_admin | salon_admin | staff | client
    day_off TEXT,
    is_active INTEGER DEFAULT 1,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL, -- coiffure | onglerie | soins | maquillage
    price_salon INTEGER NOT NULL DEFAULT 0,
    price_home INTEGER NOT NULL DEFAULT 0,
    travel_fee_zone INTEGER NOT NULL DEFAULT 0,
    promo_percent INTEGER DEFAULT 0,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    client_name TEXT NOT NULL,
    client_phone TEXT,
    service_id INTEGER,
    location_type TEXT DEFAULT 'salon', -- salon | domicile
    source_channel TEXT DEFAULT 'direct', -- direct | whatsapp | facebook | instagram | tiktok
    appointment_date TEXT NOT NULL,
    status TEXT DEFAULT 'confirmed', -- confirmed | en_route | honored | no_show | cancelled
    deposit_amount INTEGER DEFAULT 0,
    deposit_retained_as_revenue INTEGER DEFAULT 0, -- 1 si acompte non remboursable acquis en caisse prestation
    staff_1_id INTEGER,
    staff_1_share_pct INTEGER DEFAULT 100,
    staff_2_id INTEGER,
    staff_2_share_pct INTEGER DEFAULT 0,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS wig_deposits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    client_name TEXT NOT NULL,
    client_phone TEXT NOT NULL,
    wig_description TEXT NOT NULL,
    deposited_at TEXT NOT NULL,
    due_at TEXT NOT NULL,
    status TEXT DEFAULT 'en_depot', -- en_depot | remis_retire
    returned_at TEXT,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL, -- meches | perruques | soins | parfums | maquillage
    sale_price INTEGER NOT NULL DEFAULT 0,
    stock_qty INTEGER NOT NULL DEFAULT 0,
    min_stock_alert INTEGER NOT NULL DEFAULT 3,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS stock_adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    replacement_product_id INTEGER,
    reason TEXT NOT NULL, -- exchange_shade | exchange_defect | internal_use | breakage | expired
    qty_change INTEGER NOT NULL DEFAULT 0,
    price_diff INTEGER NOT NULL DEFAULT 0, -- différence payée ou remboursée en caisse boutique
    notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    register_type TEXT NOT NULL, -- salon_services | boutique_products
    entry_kind TEXT NOT NULL, -- sale | deposit_retained | transfer_in | transfer_out | credit_payment
    payment_method TEXT DEFAULT 'cash', -- cash | mobile_money | card
    amount INTEGER NOT NULL DEFAULT 0,
    label TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS payroll_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    staff_id INTEGER NOT NULL,
    period_label TEXT NOT NULL, -- ex: 2026-12
    base_salary INTEGER DEFAULT 0,
    commissions_total INTEGER DEFAULT 0,
    bonus_amount INTEGER DEFAULT 0,
    advance_deduction INTEGER DEFAULT 0,
    retention_amount INTEGER DEFAULT 0,
    net_pay INTEGER DEFAULT 0,
    notified_at TEXT,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

CREATE TABLE IF NOT EXISTS reminders_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    salon_id INTEGER NOT NULL,
    target_type TEXT NOT NULL, -- credit_late | wig_48h | appointment_reminder
    recipient_name TEXT NOT NULL,
    recipient_phone TEXT,
    pre_filled_message TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (salon_id) REFERENCES salons(id)
);

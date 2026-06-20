-- =====================================================
-- Ayoub Gestion Desktop — Schema SQL complet
-- =====================================================

CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    email       TEXT    NOT NULL UNIQUE,
    password    TEXT    NOT NULL,
    role        TEXT    NOT NULL DEFAULT 'user',
    city        TEXT,
    phone       TEXT,
    avatar      TEXT,
    active      INTEGER DEFAULT 1,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL DEFAULT 1,
    company     TEXT    NOT NULL,
    ice         TEXT,
    email       TEXT,
    phone       TEXT,
    city        TEXT,
    address     TEXT,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS fournisseurs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL DEFAULT 1,
    company     TEXT    NOT NULL,
    ice         TEXT,
    email       TEXT,
    phone       TEXT,
    city        TEXT,
    address     TEXT,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS commandes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL DEFAULT 1,
    ref          TEXT    NOT NULL UNIQUE,
    type         TEXT,
    person_id    INTEGER,
    bon_commande TEXT,
    prix_total   REAL,
    date         TEXT,
    statut       TEXT,
    pdf_path     TEXT,
    created_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS devis (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL DEFAULT 1,
    reference   TEXT    NOT NULL UNIQUE,
    client_id   INTEGER,
    objet       TEXT,
    date        TEXT,
    montant_ht  REAL,
    montant_ttc REAL,
    statut      TEXT,
    created_at  TEXT    NOT NULL,
    FOREIGN KEY(client_id) REFERENCES clients(id)
);

CREATE TABLE IF NOT EXISTS factures (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL DEFAULT 1,
    invoice_number TEXT    NOT NULL UNIQUE,
    client_id      INTEGER,
    commande_ref   TEXT,
    date           TEXT,
    montant_ht     REAL,
    tva            INTEGER,
    montant_ttc    REAL,
    statut         TEXT,
    created_at     TEXT    NOT NULL,
    FOREIGN KEY(client_id) REFERENCES clients(id)
);

CREATE TABLE IF NOT EXISTS produits (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL DEFAULT 1,
    name        TEXT    NOT NULL,
    sku         TEXT,
    price       REAL,
    stock       INTEGER DEFAULT 0,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS prestations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL DEFAULT 1,
    designation TEXT    NOT NULL,
    price       REAL,
    usages      INTEGER DEFAULT 0,
    created_at  TEXT    NOT NULL
);

-- Admin par defaut: ayoub@gmail.com / 123456 (hache bcrypt)
-- INSERT INTO users (name,email,password,role,city,phone,created_at)
-- VALUES ('Ayoub Admin','ayoub@gmail.com','<BCRYPT_HASH>','admin','Casablanca','+212600000000','2026-01-01');

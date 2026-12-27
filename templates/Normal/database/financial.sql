PRAGMA foreign_keys = ON;
BEGIN;

CREATE TABLE company (
    company_id TEXT PRIMARY KEY,
    name TEXT NOT NULL
) STRICT;

CREATE TABLE report (
    company_id TEXT REFERENCES company,
    report_id TEXT,
    title TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    disclosed_at TEXT NOT NULL,
    url TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    source_ref TEXT,
    PRIMARY KEY (company_id, report_id)
) STRICT;

CREATE TABLE account (
    account_id TEXT PRIMARY KEY,
    statement TEXT NOT NULL CHECK (statement IN ('balance', 'income', 'cash_flow', 'notes', 'narrative')),
    label TEXT NOT NULL
) STRICT;

CREATE TABLE observation (
    observation_id TEXT,
    company_id TEXT NOT NULL REFERENCES company,
    account_id TEXT NOT NULL REFERENCES account,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    scope TEXT NOT NULL,
    segment TEXT NOT NULL DEFAULT '',
    basis TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT '',
    normalized_unit TEXT NOT NULL,
    UNIQUE (company_id, account_id, period_start, period_end, scope, segment, basis, currency, normalized_unit),
    PRIMARY KEY (company_id, observation_id)
) STRICT;

CREATE TABLE disclosure (
    observation_id TEXT,
    revision INTEGER,
    company_id TEXT NOT NULL,
    report_id TEXT,
    effective_at TEXT NOT NULL,
    reason TEXT NOT NULL,
    section TEXT,
    pdf_page INTEGER,
    printed_page TEXT,
    table_name TEXT,
    locator TEXT,
    quote TEXT,
    raw_value TEXT,
    raw_unit TEXT,
    unit_evidence TEXT,
    value TEXT,
    decimals INTEGER,
    comparability_basis_id TEXT NOT NULL,
    comparability_basis_note TEXT,
    k_id TEXT,
    status TEXT NOT NULL CHECK (status IN ('人工','待核验','机检','已互证','待补')),
    verification TEXT NOT NULL,
    tag TEXT,
    note TEXT,
    PRIMARY KEY (company_id, observation_id, revision),
    FOREIGN KEY (company_id, observation_id) REFERENCES observation(company_id, observation_id),
    FOREIGN KEY (company_id, report_id) REFERENCES report,
    CHECK (status <> '待补' OR value IS NULL),
    CHECK (report_id IS NOT NULL OR status IN ('待核验', '待补'))
) STRICT;

CREATE VIEW evidence AS
SELECT o.*, a.statement, a.label, c.name, d.revision, d.effective_at, d.reason,
       d.section, d.pdf_page, d.printed_page, d.table_name, d.locator, d.quote,
       d.raw_value, d.raw_unit, d.unit_evidence, d.value, d.decimals, d.comparability_basis_id, d.comparability_basis_note,
       d.k_id, d.status, d.verification, d.tag, d.note,
       r.report_id, r.title, r.period_start AS report_period_start, r.period_end AS report_period_end, r.disclosed_at,
       r.url, r.sha256, r.source_ref
FROM observation o
JOIN company c USING (company_id)
JOIN account a USING (account_id)
JOIN disclosure d USING (company_id, observation_id)
LEFT JOIN report r USING (company_id, report_id);

CREATE TABLE net_margin (
    calculation_id INTEGER PRIMARY KEY,
    company_id TEXT NOT NULL,
    as_of TEXT NOT NULL,
    formula TEXT NOT NULL,
    formula_version INTEGER NOT NULL,
    percent TEXT NOT NULL,
    profit_id TEXT NOT NULL,
    profit_revision INTEGER NOT NULL,
    revenue_id TEXT NOT NULL,
    revenue_revision INTEGER NOT NULL,
    FOREIGN KEY (company_id, profit_id, profit_revision) REFERENCES disclosure,
    FOREIGN KEY (company_id, revenue_id, revenue_revision) REFERENCES disclosure
) STRICT;
COMMIT;

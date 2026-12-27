PRAGMA foreign_keys = ON;
BEGIN;

CREATE TABLE company (
    company_id TEXT PRIMARY KEY,
    name TEXT NOT NULL
) STRICT;

CREATE TABLE financial_report (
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

CREATE TABLE financial_statement_item (
    financial_statement_item_id TEXT PRIMARY KEY,
    statement TEXT NOT NULL CHECK (statement IN ('balance', 'income', 'cash_flow', 'notes', 'narrative')),
    label TEXT NOT NULL
) STRICT;

CREATE TABLE financial_observation (
    observation_id TEXT,
    company_id TEXT NOT NULL REFERENCES company,
    financial_statement_item_id TEXT NOT NULL REFERENCES financial_statement_item,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    scope TEXT NOT NULL,
    segment TEXT NOT NULL DEFAULT '',
    basis TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT '',
    normalized_unit TEXT NOT NULL,
    field TEXT NOT NULL CHECK (trim(field) <> '' AND instr(field, '__period_') = 0),
    period_kind TEXT NOT NULL CHECK (period_kind IN (
        'annual', 'quarter', 'half_year', 'month', 'cumulative', 'rolling', 'instant', 'custom', 'duration'
    )),
    CHECK (financial_statement_item_id = field OR financial_statement_item_id = field || '__period_' || period_kind
           OR (period_kind = 'duration' AND instr(financial_statement_item_id, field || '__period_') = 1)),
    CHECK (date(period_start, '+0 days') IS period_start AND date(period_end, '+0 days') IS period_end),
    CHECK ((period_kind = 'instant' AND period_start = period_end)
        OR (period_kind <> 'instant' AND period_start < period_end)),
    UNIQUE (company_id, field, period_kind, period_start, period_end, scope, segment, basis, currency, normalized_unit,
            financial_statement_item_id),
    PRIMARY KEY (company_id, observation_id)
) STRICT;

CREATE TABLE financial_disclosure (
    observation_id TEXT,
    revision INTEGER,
    company_id TEXT NOT NULL,
    report_id TEXT,
    effective_at TEXT NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    evidence_ref TEXT,
    assurance TEXT,
    approximate INTEGER NOT NULL DEFAULT 0 CHECK (approximate IN (0,1)),
    comparison TEXT CHECK (comparison IN ('<','<=','>','>=')),
    bound_value TEXT,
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
    FOREIGN KEY (company_id, observation_id) REFERENCES financial_observation(company_id, observation_id),
    FOREIGN KEY (company_id, report_id) REFERENCES financial_report,
    CHECK ((comparison IS NULL AND bound_value IS NULL)
        OR (comparison IS NOT NULL AND bound_value IS NOT NULL AND value IS NULL)),
    CHECK (status <> '待补' OR value IS NULL),
    CHECK (report_id IS NOT NULL OR status IN ('待核验', '待补'))
) STRICT;

CREATE VIEW disclosure_evidence AS
SELECT o.*, a.statement, a.label, c.name, d.revision, d.effective_at, d.reason,
       d.recorded_at, d.evidence_ref, d.assurance, d.approximate, d.comparison, d.bound_value,
       d.section, d.pdf_page, d.printed_page, d.table_name, d.locator, d.quote,
       d.raw_value, d.raw_unit, d.unit_evidence, d.value, d.decimals, d.comparability_basis_id, d.comparability_basis_note,
       d.k_id, d.status, d.verification, d.tag, d.note,
       r.report_id, r.title, r.period_start AS report_period_start, r.period_end AS report_period_end, r.disclosed_at,
       r.url, r.sha256, r.source_ref
FROM financial_observation o
JOIN company c USING (company_id)
JOIN financial_statement_item a USING (financial_statement_item_id)
JOIN financial_disclosure d USING (company_id, observation_id)
LEFT JOIN financial_report r USING (company_id, report_id);

CREATE TABLE financial_calculation (
    company_id TEXT REFERENCES company,
    calculation_id TEXT,
    revision INTEGER,
    label TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    scope TEXT NOT NULL,
    basis TEXT NOT NULL,
    formula TEXT NOT NULL,
    formula_version INTEGER NOT NULL,
    as_of TEXT,
    calculated_at TEXT,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    value TEXT,
    unit TEXT,
    approximate INTEGER NOT NULL DEFAULT 0 CHECK (approximate IN (0,1)),
    status TEXT NOT NULL CHECK (status IN ('人工','待核验','机检','已互证','待补')),
    verification TEXT NOT NULL,
    evidence_ref TEXT,
    note TEXT,
    period_kind TEXT,
    PRIMARY KEY (company_id, calculation_id, revision),
    CHECK (status <> '待补' OR value IS NULL)
) STRICT;

CREATE TABLE financial_calculation_input (
    company_id TEXT,
    calculation_id TEXT,
    revision INTEGER,
    role TEXT,
    observation_id TEXT,
    input_calculation_id TEXT,
    input_revision INTEGER NOT NULL,
    PRIMARY KEY (company_id, calculation_id, revision, role),
    CHECK ((observation_id IS NULL) <> (input_calculation_id IS NULL)),
    FOREIGN KEY (company_id, calculation_id, revision) REFERENCES financial_calculation,
    FOREIGN KEY (company_id, observation_id, input_revision) REFERENCES financial_disclosure,
    FOREIGN KEY (company_id, input_calculation_id, input_revision) REFERENCES financial_calculation
) STRICT;
COMMIT;

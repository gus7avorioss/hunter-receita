-- Prospecção de Novos · Sankhya Filial BH · schema inicial (Cloudflare D1 / SQLite)
-- leads: recarregada todo mês pelo pipeline (não editar à mão).
-- trabalho: o que o time registra sobre cada empresa; sobrevive às recargas mensais.

CREATE TABLE IF NOT EXISTS leads (
  cnpj_basico           TEXT PRIMARY KEY,          -- 8 caracteres (pode ser alfanumérico a partir de 07/2026)
  cnpj                  TEXT NOT NULL,             -- 14 caracteres da unidade de referência na região
  razao_social          TEXT NOT NULL,
  nome_fantasia         TEXT,
  segmento              TEXT NOT NULL,
  subsegmento           TEXT,
  cnae                  TEXT,
  municipio             TEXT,
  mesorregiao           TEXT,
  endereco              TEXT,
  bairro                TEXT,
  cep                   TEXT,
  telefone1             TEXT,
  telefone2             TEXT,
  email                 TEXT,                      -- e-mail cadastral (muitas vezes é do contador)
  data_abertura         TEXT,                      -- AAAA-MM-DD
  capital_social        REAL,
  porte                 TEXT,                      -- ME | EPP | Demais | Não informado
  optante_simples       INTEGER NOT NULL DEFAULT 0,
  exclusao_simples      TEXT,
  n_estabelecimentos    INTEGER NOT NULL DEFAULT 1,-- unidades ativas no Brasil
  n_unidades_regiao     INTEGER NOT NULL DEFAULT 1,
  ultima_unidade        TEXT,                      -- abertura da filial mais recente
  sede_fora_area        INTEGER NOT NULL DEFAULT 0,
  sede_uf               TEXT,
  fila                  TEXT NOT NULL,             -- Inside | SMB
  confirmar_faturamento INTEGER NOT NULL DEFAULT 0,
  nota                  INTEGER NOT NULL DEFAULT 0,
  motivos               TEXT,
  mes_base              TEXT NOT NULL              -- AAAA-MM da base da Receita
);
CREATE INDEX IF NOT EXISTS ix_leads_fila_nota ON leads(fila, nota DESC);
CREATE INDEX IF NOT EXISTS ix_leads_segmento ON leads(segmento, subsegmento);
CREATE INDEX IF NOT EXISTS ix_leads_meso ON leads(mesorregiao, municipio);

CREATE TABLE IF NOT EXISTS trabalho (
  cnpj_basico     TEXT PRIMARY KEY,
  status          TEXT NOT NULL DEFAULT 'novo',    -- novo | em_contato | reuniao | oportunidade | descartado
  executivo_id    TEXT,
  fila_corrigida  TEXT,                            -- Inside | SMB, quando o executivo confirma o faturamento
  faturamento     TEXT,                            -- faixa informada pelo cliente
  motivo_descarte TEXT,
  obs             TEXT,
  atualizado_em   TEXT,
  atualizado_por  TEXT
);
CREATE INDEX IF NOT EXISTS ix_trabalho_exec ON trabalho(executivo_id, status);

CREATE TABLE IF NOT EXISTS base_info (
  chave TEXT PRIMARY KEY,
  valor TEXT NOT NULL
);

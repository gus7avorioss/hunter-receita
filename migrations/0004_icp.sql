-- Hunter · lista ICP importada do sistema da Sankhya (exportação "Exportacao_Completa_ICP").
-- Pode rodar mais de uma vez (IF NOT EXISTS).
CREATE TABLE IF NOT EXISTS icp (
  cnpj_basico         TEXT PRIMARY KEY,
  cnpj                TEXT NOT NULL,
  arquivo             TEXT,
  importado_em        TEXT NOT NULL,
  importado_por       TEXT,
  faixa_faturamento   TEXT,             -- como veio do sistema (ex.: "R$10M - R$30M")
  fat_min             REAL,             -- em R$ milhões
  fat_max             REAL,             -- em R$ milhões (NULL = sem teto)
  funcionarios_faixa  TEXT,
  funcionarios_total  INTEGER,
  gmo                 TEXT,             -- GMO EIP Sankhya: Alto | Medio | Baixo | Evitar
  tendencia           TEXT,             -- EM CRESCIMENTO | ESTAVEL | EM DECLINIO
  ex_cliente          INTEGER NOT NULL DEFAULT 0,
  data_cancelamento   TEXT,
  website             TEXT,
  linkedin            TEXT,
  instagram           TEXT,
  tel_principal       TEXT,
  email_principal     TEXT,
  contatos_quentes    TEXT,
  regime_tributario   TEXT,
  regiao_comercial    TEXT,
  bonus               INTEGER NOT NULL DEFAULT 0,   -- pontos somados à nota do Hunter
  dados               TEXT NOT NULL                 -- JSON com todas as colunas da exportação
);
CREATE INDEX IF NOT EXISTS ix_icp_gmo ON icp(gmo);

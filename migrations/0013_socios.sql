-- Sócios e administradores (quadro societário da Receita), carregados pela base mensal.
-- O CPF vem mascarado pela Receita e não é guardado.
CREATE TABLE IF NOT EXISTS socios (
  cnpj_basico  TEXT NOT NULL,
  nome         TEXT NOT NULL,
  tipo         TEXT,               -- PF | PJ
  qualificacao TEXT,               -- Sócio-administrador, Diretor, Presidente…
  data_entrada TEXT,               -- AAAA-MM-DD
  ordem        INTEGER NOT NULL DEFAULT 0   -- quem costuma decidir primeiro
);
CREATE INDEX IF NOT EXISTS idx_socios_empresa ON socios (cnpj_basico);

-- LinkedIn da empresa, informado na ficha
ALTER TABLE trabalho ADD COLUMN linkedin_empresa TEXT;

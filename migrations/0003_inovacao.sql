-- Prospecção de Novos · retornos agendados (lista do dia) e análises de IA da ficha.
-- Pode rodar mais de uma vez (IF NOT EXISTS).

-- Data combinada para voltar a falar com a empresa.
CREATE TABLE IF NOT EXISTS retornos (
  cnpj_basico   TEXT PRIMARY KEY,
  data          TEXT NOT NULL,        -- AAAA-MM-DD
  executivo_id  TEXT,
  criado_em     TEXT NOT NULL,
  criado_por    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_retornos_exec ON retornos(executivo_id, data);

-- Análise gerada pela IA (Cloudflare Workers AI) a partir do site e dos dados da Receita.
CREATE TABLE IF NOT EXISTS ia_analises (
  cnpj_basico  TEXT PRIMARY KEY,
  site         TEXT,
  conteudo     TEXT NOT NULL,         -- JSON: resumo, dores, abordagem, perguntas, observacoes
  modelo       TEXT,
  gerado_em    TEXT NOT NULL,
  gerado_por   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ia_por ON ia_analises(gerado_por, gerado_em);

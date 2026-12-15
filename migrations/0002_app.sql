-- Prospecção de Novos · app das filas: login próprio, histórico de cada empresa e registro de atividades.
-- Pode rodar mais de uma vez (IF NOT EXISTS).

CREATE TABLE IF NOT EXISTS usuarios (
  id             TEXT PRIMARY KEY,
  email          TEXT NOT NULL UNIQUE COLLATE NOCASE,
  nome           TEXT NOT NULL,
  perfil         TEXT NOT NULL DEFAULT 'executivo',  -- admin | gestor | executivo | leitura
  senha_hash     TEXT NOT NULL,
  senha_salt     TEXT NOT NULL,
  trocar_senha   INTEGER NOT NULL DEFAULT 1,
  ativo          INTEGER NOT NULL DEFAULT 1,
  falhas         INTEGER NOT NULL DEFAULT 0,
  bloqueado_ate  TEXT,
  ultimo_acesso  TEXT,
  criado_em      TEXT NOT NULL,
  atualizado_em  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessoes (
  token_hash  TEXT PRIMARY KEY,
  usuario_id  TEXT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  criado_em   TEXT NOT NULL,
  expira_em   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sessoes_usuario ON sessoes(usuario_id);

-- Linha do tempo de cada empresa: mudanças de status, quem assumiu, anotações.
CREATE TABLE IF NOT EXISTS historico (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  cnpj_basico  TEXT NOT NULL,
  em           TEXT NOT NULL,
  por          TEXT NOT NULL,     -- nome de quem fez
  tipo         TEXT NOT NULL,     -- status | responsavel | nota | dados
  texto        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_historico_empresa ON historico(cnpj_basico, id);

-- Registro geral (painel do gestor).
CREATE TABLE IF NOT EXISTS atividades (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  em         TEXT NOT NULL,
  por        TEXT,
  tipo       TEXT NOT NULL,
  ref_id     TEXT,
  descricao  TEXT
);
CREATE INDEX IF NOT EXISTS ix_atividades_em ON atividades(em);

CREATE INDEX IF NOT EXISTS ix_trabalho_status ON trabalho(status);

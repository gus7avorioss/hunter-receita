-- Registro de uso do app e das tentativas de login (igual ao Farmer). Só o administrador consulta.
CREATE TABLE IF NOT EXISTS acessos (usuario_id TEXT NOT NULL, dia TEXT NOT NULL, primeiro TEXT NOT NULL, ultimo TEXT NOT NULL,
  segundos INTEGER NOT NULL DEFAULT 0, telas TEXT NOT NULL DEFAULT '{}', fichas INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (usuario_id, dia));
CREATE TABLE IF NOT EXISTS tentativas_login (id INTEGER PRIMARY KEY AUTOINCREMENT, em TEXT NOT NULL, email TEXT, usuario_id TEXT,
  resultado TEXT NOT NULL, motivo TEXT, ip TEXT, local TEXT, navegador TEXT);
CREATE INDEX IF NOT EXISTS idx_tent_em ON tentativas_login (em);

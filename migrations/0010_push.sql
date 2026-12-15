-- Aparelhos com avisos de prazo do Ploomes ativos (Web Push). O app também cria sozinho ao abrir.
CREATE TABLE IF NOT EXISTS push_inscricoes (endpoint TEXT PRIMARY KEY, usuario_id TEXT NOT NULL, inscricao TEXT NOT NULL,
  criado_em TEXT NOT NULL, ultimo_envio TEXT, falhas INTEGER NOT NULL DEFAULT 0);

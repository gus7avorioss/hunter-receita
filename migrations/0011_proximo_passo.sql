-- Próximo passo da conta: tipo de ação e descrição (o app também cria sozinho ao abrir).
ALTER TABLE retornos ADD COLUMN tipo TEXT;
ALTER TABLE retornos ADD COLUMN descricao TEXT;

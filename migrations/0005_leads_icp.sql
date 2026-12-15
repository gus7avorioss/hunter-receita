-- Hunter · marca ICP e nota original da Receita na tabela de empresas.
-- ALTER TABLE não tem "IF NOT EXISTS": a rodada mensal ignora o erro "duplicate column" quando já aplicado.
ALTER TABLE leads ADD COLUMN icp INTEGER NOT NULL DEFAULT 0;
ALTER TABLE leads ADD COLUMN nota_base INTEGER;

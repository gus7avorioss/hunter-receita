-- Hunter · índice para o filtro "Só ICP". Pode rodar mais de uma vez.
CREATE INDEX IF NOT EXISTS ix_leads_icp ON leads(icp, nota DESC);

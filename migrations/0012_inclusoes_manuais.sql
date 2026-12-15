-- Empresas incluídas à mão no Hunter (fora das regras de porte/região), para a rodada mensal não apagar.
-- Se no mês seguinte a empresa aparecer normalmente na base da Receita, os dados dela são atualizados.
CREATE TABLE IF NOT EXISTS inclusoes_manuais (
  cnpj_basico  TEXT PRIMARY KEY,
  motivo       TEXT,
  incluido_por TEXT,
  incluido_em  TEXT
);

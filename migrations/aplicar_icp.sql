-- Reaplica a lista ICP sobre a base do mês (rodado no fim de cada carga e depois de cada importação).
-- A nota original da Receita fica em nota_base; a nota final soma o bônus do ICP (GMO e tendência).
-- Com faturamento estimado pelo sistema, a fila passa a seguir o faturamento (até R$ 10 mi = Inside).
UPDATE leads SET nota_base = nota WHERE nota_base IS NULL;
UPDATE leads SET nota = nota_base, icp = 0 WHERE icp = 1 AND cnpj_basico NOT IN (SELECT cnpj_basico FROM icp);
UPDATE leads SET
  icp = 1,
  nota = MAX(0, MIN(100, leads.nota_base + i.bonus)),
  fila = CASE WHEN i.fat_max IS NOT NULL AND i.fat_max <= 10 THEN 'Inside' WHEN i.fat_min IS NOT NULL AND i.fat_min >= 10 THEN 'SMB' ELSE leads.fila END,
  confirmar_faturamento = CASE WHEN i.fat_min IS NOT NULL THEN 0 ELSE leads.confirmar_faturamento END
FROM icp i WHERE i.cnpj_basico = leads.cnpj_basico;
DELETE FROM base_info WHERE chave LIKE 'resumo:%' OR chave LIKE 'filtros:%';

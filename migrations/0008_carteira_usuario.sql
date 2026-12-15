-- Carteira do usuário: Inside, SMB ou Todas. Executivo e consulta só veem a fila da carteira; sem valor = SMB.
ALTER TABLE usuarios ADD COLUMN carteira TEXT;

# Hunter · base mensal da Receita

Rodada mensal que monta a lista de prospecção do **Hunter** (Sankhya Filial BH) a partir dos dados abertos do CNPJ da Receita Federal e grava o resultado no banco D1 `prospeccao`, no Cloudflare.

O repositório é público para a rodada não consumir minutos do GitHub Actions. Ele contém só o código que baixa e filtra dados que já são públicos. O app Hunter, os usuários e a lista ICP ficam no repositório privado `prospeccao-novos` e no banco D1. A chave do Cloudflare fica em Settings → Secrets e não aparece nos logs.

## Como funciona

O GitHub Actions roda todo dia 20, às 02h41 de Brasília, ou quando você clicar em Actions → **Base mensal da Receita** → **Run workflow**. Na rodada agendada, se o Hunter já tem o mês mais recente, nada é baixado.

1. **listar**: descobre o mês mais recente publicado pela Receita e liga os municípios às mesorregiões do IBGE.
2. **estab**: um job por arquivo `Estabelecimentos*.zip`. Guarda as unidades ativas nas três mesorregiões, com CNAE do ICP.
3. **basicos**: junta a lista de empresas encontradas.
4. **empresas** e **simples**: buscam razão social, natureza jurídica, capital, porte e Simples/MEI dessas empresas.
5. **montar**: aplica filtros, fila e nota, carrega no D1 e reaplica a lista ICP importada no app (`migrations/aplicar_icp.sql`).

## Quando a Receita trava

O servidor da Receita é lento e às vezes para de responder a um arquivo. Cada download tem no máximo 40 minutos (`RF_PRAZO_MIN`). Se o prazo acabar, o job fica vermelho, mas o que já foi baixado fica guardado no cache. Na tela da rodada, clique em **Re-run failed jobs**: só os jobs que falharam rodam de novo, e cada um continua do ponto onde parou.

## Regras

Ficam em `pipeline/regras.py`: mesorregiões, municípios-polo, CNAEs por segmento e subsegmento, porte mínimo (EPP), corte para SMB e pesos da nota. As tabelas do banco estão em `migrations/`. A rodada aplica todas antes de carregar a base.

## Segredos necessários

Em Settings → Secrets and variables → Actions:

- `CLOUDFLARE_API_TOKEN`: chave com permissão D1 · Editar.
- `CLOUDFLARE_ACCOUNT_ID`: ID da conta Cloudflare.

Testes: `python -m pytest tests`.

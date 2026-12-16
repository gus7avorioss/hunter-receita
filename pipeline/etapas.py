"""Etapas do pipeline mensal. Cada etapa é um subcomando:

  python -m pipeline.etapas listar                       mês mais recente e arquivos (JSON)
  python -m pipeline.etapas baixar  MES NOME DESTINO     baixa um zip da Receita
  python -m pipeline.etapas mapa    Municipios.zip mapa.json
  python -m pipeline.etapas estab   EstabelecimentosN.zip mapa.json PASTA_SAIDA
  python -m pipeline.etapas basicos PASTA basicos.txt
  python -m pipeline.etapas empresas EmpresasN.zip basicos.txt saida.csv.gz
  python -m pipeline.etapas simples Simples.zip basicos.txt saida.csv.gz
  python -m pipeline.etapas socios  SociosN.zip basicos.txt saida.csv.gz
  python -m pipeline.etapas montar  PASTA mapa.json MES PASTA_SAIDA

As etapas "estab" e "empresas" rodam em paralelo, um arquivo por job, no GitHub Actions.
"""
import csv
import glob
import gzip
import json
import os
import sys
import urllib.request
from collections import Counter
from datetime import date

from . import regras as R
from . import rf

IBGE = "https://servicodados.ibge.gov.br/api/v1/localidades/mesorregioes/{}/municipios"
PORTES = {"00": "Não informado", "01": "ME", "03": "EPP", "05": "Demais"}

# Colunas dos arquivos da Receita (layout dos dados abertos do CNPJ)
E_BASICO, E_ORDEM, E_DV, E_MATRIZ, E_FANTASIA, E_SITUACAO = 0, 1, 2, 3, 4, 5
E_INICIO, E_CNAE, E_TIPO_LOG, E_LOG, E_NUM, E_COMPL, E_BAIRRO, E_CEP, E_UF, E_MUN = 10, 11, 13, 14, 15, 16, 17, 18, 19, 20
E_DDD1, E_TEL1, E_DDD2, E_TEL2, E_EMAIL = 21, 22, 23, 24, 27

CAMPOS_REGIAO = ["cnpj_basico", "cnpj", "matriz", "nome_fantasia", "inicio", "cnae", "segmento",
                 "subsegmento", "mun_rf", "endereco", "bairro", "cep", "telefone1", "telefone2", "email"]


def _gz_writer(caminho, campos):
    f = gzip.open(caminho, "wt", encoding="utf-8", newline="")
    w = csv.writer(f)
    w.writerow(campos)
    return f, w


def _gz_reader(caminho):
    with gzip.open(caminho, "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def _ler_basicos(caminho):
    with open(caminho) as f:
        return {l.strip() for l in f if l.strip()}


# ------------------------------------------------------------------ listar / baixar
def cmd_listar():
    mes = os.environ.get("RF_MES") or rf.mes_mais_recente()
    arqs = rf.arquivos_do_mes(mes)
    grupo = lambda p: sorted(n for n in arqs if n.lower().startswith(p))
    # Arquivo grande é baixado em partes, cada uma num job (outro computador do GitHub):
    # o firewall da Receita passa a recusar pedaços quando um mesmo IP baixa demais.
    limite = int(float(os.environ.get("RF_PARTE_MB") or 200) * 1e6)
    trechos, grandes = [], []
    for nome in sorted(arqs):
        tam = arqs[nome] or 0
        if tam > limite * 1.5 and not nome.lower().startswith("municipios"):
            grandes.append(nome)
            for n, (a, b) in enumerate(rf.partes(tam, limite)):
                trechos.append({"arquivo": nome, "parte": f"{n:03d}", "inicio": a, "fim": b})
    print(json.dumps({"mes": mes, "estabelecimentos": grupo("estabelecimentos"),
                      "empresas": grupo("empresas"), "simples": grupo("simples"), "socios": grupo("socios"),
                      "municipios": grupo("municipios"), "grandes": grandes, "partes": trechos}))


def cmd_baixar(mes, nome, destino, rodadas=3, inicio=None, fim=None):
    """Se um pedaço teimar em falhar, espera e retoma de onde parou (o que já baixou fica).
    RF_PRAZO_MIN (minutos) limita o tempo total: passou disso, salva o progresso e falha,
    para o job não gastar horas de GitHub Actions esperando a Receita. Rodar de novo
    ("Re-run failed jobs") continua do pedaço onde parou."""
    import time
    minutos = float(os.environ.get("RF_PRAZO_MIN") or 0)
    prazo = time.time() + minutos * 60 if minutos else None
    for rodada in range(1, rodadas + 1):
        try:
            rf.baixar(mes, nome, destino, log=lambda m: print(m, flush=True), prazo=prazo,
                     trecho=(int(inicio), int(fim)) if inicio is not None else None)
            return
        except rf.PrazoEsgotado:
            print(f"::error::{nome}: a Receita está lenta e o prazo de {minutos:.0f} min acabou. "
                  "O que já foi baixado ficou salvo: use Re-run failed jobs para continuar.", flush=True)
            raise
        except RuntimeError as e:
            if rodada == rodadas or (prazo and time.time() + 180 > prazo):
                raise
            print(f"download interrompido ({e}); retomando em 3 min (rodada {rodada + 1} de {rodadas})", flush=True)
            time.sleep(180)


def cmd_baixar_parte(mes, nome, inicio, fim, destino):
    cmd_baixar(mes, nome, destino, inicio=inicio, fim=fim)


def cmd_juntar(pasta, destino):
    """Junta as partes (parte-000.bin, parte-001.bin...) de volta no arquivo original."""
    nomes = sorted(glob.glob(os.path.join(pasta, "**", "parte-*.bin"), recursive=True),
                   key=os.path.basename)
    if not nomes:
        raise SystemExit(f"nenhuma parte em {pasta}")
    with open(destino, "wb") as saida:
        for n in nomes:
            with open(n, "rb") as f:
                while bloco := f.read(16 * 1024 * 1024):
                    saida.write(bloco)
    print(f"{destino}: {len(nomes)} partes, {os.path.getsize(destino)/1e6:.0f} MB", flush=True)


# ------------------------------------------------------------------ mapa de municípios
def cmd_mapa(municipios_zip, saida, ibge_json=None):
    """Liga o código de município da Receita à mesorregião do IBGE, pelo nome."""
    if ibge_json:   # usado nos testes
        ibge = json.load(open(ibge_json))
    else:
        ibge = {}
        for meso in R.MESORREGIOES:
            with urllib.request.urlopen(IBGE.format(meso), timeout=60) as r:
                ibge[str(meso)] = [m["nome"] for m in json.load(r)]
    alvo = {}
    for meso, nomes in ibge.items():
        for nome in nomes:
            alvo[R.normalizar_nome(nome)] = (nome, int(meso))
    mapa, achados, nomes_rf = {}, set(), set()
    for cod, desc, *_ in rf.linhas(municipios_zip):
        n = R.normalizar_nome(desc)
        nomes_rf.add(n)
        n = R.ALIASES_MUNICIPIO.get(n, n)
        if n in alvo:
            nome, meso = alvo[n]
            mapa[cod.strip()] = {"nome": nome, "meso": meso, "polo": n in R.POLOS}
            achados.add(n)
    json.dump(mapa, open(saida, "w"), ensure_ascii=False)
    print(f"mapa: {len(achados)} de {len(alvo)} municípios do IBGE ligados a códigos da Receita")
    import difflib
    for n in sorted(set(alvo) - achados):
        parecidos = difflib.get_close_matches(n, nomes_rf, n=3, cutoff=0.8)
        print(f"ATENÇÃO, sem correspondência na Receita: {alvo[n][0]}"
              + (f" (parecidos na Receita: {', '.join(parecidos)}; incluir em ALIASES_MUNICIPIO)" if parecidos else ""))


# ------------------------------------------------------------------ estabelecimentos
def cmd_estab(zip_estab, mapa_json, pasta):
    """Um arquivo EstabelecimentosN.zip gera:
    regiao_N.csv.gz   estabelecimentos ativos, em MG, nas 3 mesorregiões, com CNAE do ICP
    agg_N.csv.gz      por empresa (cnpj_basico), em todo o Brasil: nº de unidades ativas,
                      abertura da unidade mais recente e dados da matriz
    """
    mapa = json.load(open(mapa_json))
    os.makedirs(pasta, exist_ok=True)
    sufixo = os.path.splitext(os.path.basename(zip_estab))[0]
    freg, wreg = _gz_writer(os.path.join(pasta, f"regiao_{sufixo}.csv.gz"), CAMPOS_REGIAO)
    agg = {}  # basico -> [n_ativos, ultima_filial(AAAAMMDD), matriz_uf, matriz_mun, matriz_inicio]
    lidas = na_regiao = 0
    for c in rf.linhas(zip_estab):
        lidas += 1
        if len(c) < 28 or c[E_SITUACAO] != R.SITUACAO_ATIVA:
            continue
        b = c[E_BASICO]
        a = agg.get(b)
        if a is None:
            a = agg[b] = [0, "", "", "", ""]
        a[0] += 1
        if c[E_MATRIZ] == "1":
            a[2], a[3], a[4] = c[E_UF], c[E_MUN], c[E_INICIO]
        elif c[E_INICIO] > a[1]:
            a[1] = c[E_INICIO]
        if c[E_UF] != "MG" or c[E_MUN] not in mapa:
            continue
        seg = R.classificar_cnae(c[E_CNAE])
        if not seg:
            continue
        na_regiao += 1
        endereco = " ".join(x for x in (c[E_TIPO_LOG], c[E_LOG], c[E_NUM], c[E_COMPL]) if x.strip())
        tel = lambda d, t: f"({d}) {t}" if t.strip() else ""
        wreg.writerow([b, b + c[E_ORDEM] + c[E_DV], c[E_MATRIZ], c[E_FANTASIA], c[E_INICIO], c[E_CNAE],
                       seg[0], seg[1], c[E_MUN], endereco, c[E_BAIRRO], c[E_CEP],
                       tel(c[E_DDD1], c[E_TEL1]), tel(c[E_DDD2], c[E_TEL2]), c[E_EMAIL].lower()])
    freg.close()
    fagg, wagg = _gz_writer(os.path.join(pasta, f"agg_{sufixo}.csv.gz"),
                            ["cnpj_basico", "n_ativos", "ultima_filial", "matriz_uf", "matriz_mun", "matriz_inicio"])
    for b, a in agg.items():
        wagg.writerow([b, *a])
    fagg.close()
    print(f"{sufixo}: {lidas} linhas, {len(agg)} empresas ativas, {na_regiao} unidades na região/ICP")


def cmd_basicos(pasta, saida):
    basicos = set()
    for arq in glob.glob(os.path.join(pasta, "**", "regiao_*.csv.gz"), recursive=True):
        basicos.update(r["cnpj_basico"] for r in _gz_reader(arq))
    with open(saida, "w") as f:
        f.write("\n".join(sorted(basicos)))
    print(f"{len(basicos)} empresas com unidade na região")


# ------------------------------------------------------------------ empresas e simples
def cmd_empresas(zip_emp, basicos_txt, saida):
    alvo = _ler_basicos(basicos_txt)
    f, w = _gz_writer(saida, ["cnpj_basico", "razao_social", "natureza", "capital", "porte"])
    n = 0
    for c in rf.linhas(zip_emp):
        if len(c) >= 6 and c[0] in alvo:
            w.writerow([c[0], c[1], c[2], R.capital(c[4]), c[5]])
            n += 1
    f.close()
    print(f"{os.path.basename(zip_emp)}: {n} empresas da região")


def cmd_simples(zip_simples, basicos_txt, saida):
    alvo = _ler_basicos(basicos_txt)
    f, w = _gz_writer(saida, ["cnpj_basico", "opcao_simples", "data_exclusao_simples", "opcao_mei"])
    n = 0
    for c in rf.linhas(zip_simples):
        if len(c) >= 5 and c[0] in alvo:
            w.writerow([c[0], c[1], c[3], c[4]])
            n += 1
    f.close()
    print(f"Simples: {n} empresas da região")


# Quadro societário (sócios e administradores). O CPF vem mascarado pela Receita e não é guardado.
QUALIFICACOES = {
    "05": "Administrador", "08": "Conselheiro de administração", "10": "Diretor", "16": "Presidente", "17": "Procurador",
    "22": "Sócio", "28": "Sócio-gerente", "31": "Sócio ostensivo", "37": "Sócio PJ no exterior", "38": "Sócio residente no exterior",
    "47": "Sócio", "48": "Sócio pessoa jurídica", "49": "Sócio-administrador", "52": "Sócio com capital", "53": "Sócio sem capital",
    "54": "Fundador", "59": "Produtor rural", "65": "Titular", "66": "Titular residente no exterior", "70": "Administrador",
    "71": "Conselheiro de administração", "72": "Diretor", "73": "Presidente", "74": "Sócio-administrador", "75": "Fundador",
    "78": "Titular pessoa jurídica", "79": "Titular pessoa jurídica",
}
# Quem costuma decidir aparece primeiro na ficha
ORDEM_QUALIF = ["Presidente", "Sócio-administrador", "Administrador", "Diretor", "Titular", "Sócio-gerente", "Fundador",
                "Conselheiro de administração", "Sócio", "Sócio com capital", "Procurador"]
CAMPOS_SOCIO = ["cnpj_basico", "nome", "tipo", "qualificacao", "data_entrada"]


def cmd_socios(zip_socios, basicos_txt, saida):
    alvo = _ler_basicos(basicos_txt)
    f, w = _gz_writer(saida, CAMPOS_SOCIO)
    n = 0
    for c in rf.linhas(zip_socios):
        # layout: basico; identificador (1 PJ, 2 PF, 3 estrangeiro); nome; cpf/cnpj; qualificação; data de entrada; ...
        if len(c) >= 6 and c[0] in alvo and c[2].strip():
            q = c[4].strip().zfill(2)
            w.writerow([c[0], c[2].strip()[:150], "PJ" if c[1] == "1" else "PF", QUALIFICACOES.get(q, "Sócio"), _iso(R.data_rf(c[5]))])
            n += 1
    f.close()
    print(f"{os.path.basename(zip_socios)}: {n} sócios de empresas da região")


def _carga_socios(pasta_glob, leads, saida, por_arquivo=8000):
    """SQL dos sócios das empresas da lista. Só substitui a tabela se os arquivos de sócios vieram."""
    arqs = pasta_glob("socios_*.csv.gz")
    if not arqs:
        return 0
    basicos = {l["cnpj_basico"] for l in leads}
    socios = [r for a in sorted(arqs) for r in _gz_reader(a) if r["cnpj_basico"] in basicos]
    rank = lambda r: ORDEM_QUALIF.index(r["qualificacao"]) if r["qualificacao"] in ORDEM_QUALIF else 99
    socios.sort(key=lambda r: (r["cnpj_basico"], rank(r), r["nome"]))
    criar = ("CREATE TABLE IF NOT EXISTS socios (cnpj_basico TEXT NOT NULL, nome TEXT NOT NULL, tipo TEXT, qualificacao TEXT, "
             "data_entrada TEXT, ordem INTEGER NOT NULL DEFAULT 0);\n"
             "CREATE INDEX IF NOT EXISTS idx_socios_empresa ON socios (cnpj_basico);\n")
    for i in range(0, max(len(socios), 1), por_arquivo):
        with open(os.path.join(saida, f"carga_socios_{i // por_arquivo:03d}.sql"), "w") as f:
            if i == 0:
                f.write(criar + "DELETE FROM socios;\n")
            for j, r in enumerate(socios[i:i + por_arquivo]):
                f.write("INSERT INTO socios (cnpj_basico, nome, tipo, qualificacao, data_entrada, ordem) VALUES "
                        f"({_sql(r['cnpj_basico'])},{_sql(r['nome'])},{_sql(r['tipo'])},{_sql(r['qualificacao'])},{_sql(r['data_entrada'])},{rank(r)});\n")
    return len(socios)


# ------------------------------------------------------------------ montar a lista final
CAMPOS_LEAD = ["cnpj_basico", "cnpj", "razao_social", "nome_fantasia", "segmento", "subsegmento", "cnae",
               "municipio", "mesorregiao", "endereco", "bairro", "cep", "telefone1", "telefone2", "email",
               "data_abertura", "capital_social", "porte", "optante_simples", "exclusao_simples",
               "n_estabelecimentos", "n_unidades_regiao", "ultima_unidade", "sede_fora_area", "sede_uf",
               "fila", "confirmar_faturamento", "nota", "motivos", "mes_base"]


def _iso(d):
    return d.isoformat() if d else ""


def cmd_montar(pasta, mapa_json, mes, saida):
    mapa = json.load(open(mapa_json))
    ref = date(int(mes[:4]), int(mes[5:7]), 1)
    arqs = lambda p: glob.glob(os.path.join(pasta, "**", p), recursive=True)

    # 1) unidades na região, agrupadas por empresa
    unidades = {}
    for arq in arqs("regiao_*.csv.gz"):
        for r in _gz_reader(arq):
            unidades.setdefault(r["cnpj_basico"], []).append(r)

    # 2) agregados nacionais (só das empresas que interessam)
    agg = {}
    for arq in arqs("agg_*.csv.gz"):
        for r in _gz_reader(arq):
            b = r["cnpj_basico"]
            if b not in unidades:
                continue
            a = agg.setdefault(b, {"n": 0, "ultima": "", "uf": "", "mun": "", "inicio": ""})
            a["n"] += int(r["n_ativos"])
            a["ultima"] = max(a["ultima"], r["ultima_filial"])
            if r["matriz_uf"]:
                a["uf"], a["mun"], a["inicio"] = r["matriz_uf"], r["matriz_mun"], r["matriz_inicio"]

    empresas = {r["cnpj_basico"]: r for arq in arqs("empresas_*.csv.gz") for r in _gz_reader(arq)}
    simples = {r["cnpj_basico"]: r for arq in arqs("simples*.csv.gz") for r in _gz_reader(arq)}

    leads, fora = [], Counter()
    for b, us in unidades.items():
        emp = empresas.get(b)
        if not emp:
            fora["sem cadastro da empresa"] += 1
            continue
        if not emp["natureza"].startswith(R.NATUREZAS_ACEITAS):
            fora["natureza jurídica fora (pública, sem fins lucrativos etc.)"] += 1
            continue
        sp = simples.get(b, {})
        if sp.get("opcao_mei") == "S":
            fora["MEI"] += 1
            continue
        optante = sp.get("opcao_simples") == "S"
        if not R.porte_aceito(emp["porte"], optante):
            fora["porte abaixo de EPP (ME ou não informado no Simples)"] += 1
            continue
        a = agg.get(b, {"n": len(us), "ultima": "", "uf": "", "mun": "", "inicio": ""})
        # unidade de referência: a matriz, se estiver na região; senão a mais antiga da região
        u = next((x for x in us if x["matriz"] == "1"), None) or min(us, key=lambda x: x["inicio"] or "99999999")
        m = mapa[u["mun_rf"]]
        cap = float(emp["capital"] or 0)
        fila, confirmar = R.faixa(optante, cap, a["n"])
        abertura = R.data_rf(a["inicio"]) or R.data_rf(u["inicio"])
        ultima = R.data_rf(a["ultima"])
        excl = R.data_rf(sp.get("data_exclusao_simples", ""))
        pts, motivos = R.nota(segmento=u["segmento"], ref=ref, abertura=abertura, ultima_filial=ultima,
                              exclusao_simples=excl, optante_simples=optante,
                              municipio_norm=R.normalizar_nome(m["nome"]), porte=emp["porte"])
        sede_fora = bool(a["uf"]) and not (a["uf"] == "MG" and a["mun"] in mapa)
        leads.append({
            "cnpj_basico": b, "cnpj": u["cnpj"], "razao_social": emp["razao_social"],
            "nome_fantasia": u["nome_fantasia"], "segmento": u["segmento"], "subsegmento": u["subsegmento"],
            "cnae": u["cnae"], "municipio": m["nome"], "mesorregiao": R.MESORREGIOES[m["meso"]],
            "endereco": u["endereco"], "bairro": u["bairro"], "cep": u["cep"],
            "telefone1": u["telefone1"], "telefone2": u["telefone2"], "email": u["email"],
            "data_abertura": _iso(abertura), "capital_social": cap, "porte": PORTES.get(emp["porte"], ""),
            "optante_simples": int(optante), "exclusao_simples": _iso(excl),
            "n_estabelecimentos": a["n"], "n_unidades_regiao": len(us), "ultima_unidade": _iso(ultima),
            "sede_fora_area": int(sede_fora), "sede_uf": a["uf"], "fila": fila,
            "confirmar_faturamento": int(confirmar), "nota": pts, "motivos": "; ".join(motivos),
            "mes_base": mes,
        })
    leads.sort(key=lambda l: (l["fila"], -l["nota"], l["razao_social"]))
    os.makedirs(saida, exist_ok=True)

    f, w = _gz_writer(os.path.join(saida, "leads.csv.gz"), CAMPOS_LEAD)
    for l in leads:
        w.writerow([l[k] for k in CAMPOS_LEAD])
    f.close()
    _gerar_sql(leads, mes, saida)
    ns = _carga_socios(arqs, leads, saida)
    print(f"Sócios e administradores: {ns}" if ns else "Sócios: arquivos não vieram, a tabela atual fica como está")
    _resumo(leads, fora, mes, saida)
    print(open(os.path.join(saida, "resumo.md")).read())


def _sql(v):
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def _gerar_sql(leads, mes, saida, por_arquivo=5000):
    """Arquivos para o D1: insere/atualiza o mês novo e só no fim apaga o mês anterior."""
    for i in range(0, max(len(leads), 1), por_arquivo):
        with open(os.path.join(saida, f"carga_{i // por_arquivo:03d}.sql"), "w") as f:
            for l in leads[i:i + por_arquivo]:
                f.write(f"INSERT OR REPLACE INTO leads ({','.join(CAMPOS_LEAD)}) VALUES "
                        f"({','.join(_sql(l[k]) for k in CAMPOS_LEAD)});\n")
    with open(os.path.join(saida, "carga_zz_final.sql"), "w") as f:
        # empresas incluídas à mão pelo administrador ficam mesmo sem aparecer na base do mês
        f.write(f"DELETE FROM leads WHERE mes_base <> {_sql(mes)} AND cnpj_basico NOT IN (SELECT cnpj_basico FROM inclusoes_manuais);\n")
        f.write(f"INSERT OR REPLACE INTO base_info (chave, valor) VALUES ('mes_base', {_sql(mes)});\n")
        # números do painel e listas de filtros são recalculados pelo app na próxima visita
        f.write("DELETE FROM base_info WHERE chave LIKE 'resumo:%' OR chave LIKE 'filtros:%';\n")


def _resumo(leads, fora, mes, saida):
    por = lambda campo: Counter(l[campo] for l in leads)
    linhas = [f"# Base de prospecção — {mes}", "", f"**{len(leads)} empresas** na lista.", ""]
    for titulo, campo in (("Fila", "fila"), ("Porte", "porte"), ("Segmento", "segmento"),
                          ("Mesorregião", "mesorregiao")):
        linhas += [f"## {titulo}", "", "| | Empresas |", "|---|---|"]
        linhas += [f"| {k} | {v} |" for k, v in por(campo).most_common()] + [""]
    faixas = Counter(("80+" if l["nota"] >= 80 else "60-79" if l["nota"] >= 60 else "40-59"
                      if l["nota"] >= 40 else "<40") for l in leads)
    linhas += ["## Nota", "", "| Faixa | Empresas |", "|---|---|"]
    linhas += [f"| {k} | {faixas[k]} |" for k in ("80+", "60-79", "40-59", "<40")] + [""]
    linhas += ["## Sinais", "",
               f"- Abriram unidade nos últimos 12 meses: {sum('abriu unidade' in l['motivos'] for l in leads)}",
               f"- Saíram do Simples nos últimos 24 meses: {sum('saiu do Simples' in l['motivos'] for l in leads)}",
               f"- Zona cinzenta (confirmar faturamento): {sum(l['confirmar_faturamento'] for l in leads)}",
               f"- Sede fora da área: {sum(l['sede_fora_area'] for l in leads)}", ""]
    if fora:
        linhas += ["## Descartadas", ""] + [f"- {k}: {v}" for k, v in fora.most_common()] + [""]
    open(os.path.join(saida, "resumo.md"), "w").write("\n".join(linhas))


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    globals()["cmd_" + cmd](*args)

"""Teste de ponta a ponta com arquivos sintéticos no layout real da Receita.

Rodar: python -m unittest discover -s tests -v
"""
import csv
import gzip
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import date

from pipeline import etapas, regras


def zip_csv(caminho, linhas):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", quotechar='"', quoting=csv.QUOTE_ALL, lineterminator="\n")
    w.writerows(linhas)
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr(os.path.basename(caminho).replace(".zip", ".CSV"), buf.getvalue().encode("cp1252"))


def estab(basico, ordem, matriz, sit, inicio, cnae, uf, mun, fantasia=""):
    linha = [""] * 30
    linha[0], linha[1], linha[2], linha[3], linha[4], linha[5] = basico, ordem, "00", matriz, fantasia, sit
    linha[10], linha[11], linha[13], linha[14], linha[15] = inicio, cnae, "RUA", "DAS FLORES", "10"
    linha[17], linha[18], linha[19], linha[20] = "CENTRO", "30000000", uf, mun
    linha[21], linha[22], linha[27] = "31", "33334444", "CONTATO@EMPRESA.COM.BR"
    return linha


MUNICIPIOS = [["4123", "BELO HORIZONTE"], ["4371", "CONTAGEM"], ["4054", "BETIM"],
              ["4361", "DIVINOPOLIS"], ["4581", "ITAUNA"], ["4671", "JUIZ DE FORA"],
              ["4089", "BARBACENA"], ["7107", "SAO PAULO"]]
IBGE = {"3107": ["Belo Horizonte", "Contagem", "Betim"],
        "3109": ["Divinópolis", "Itaúna"],
        "3112": ["Juiz de Fora", "Pingo-d'Água"]}

ESTAB_1 = [
    estab("11111111", "0001", "1", "02", "20180510", "2511000", "MG", "4371", "METAL A"),   # A matriz
    estab("88888888", "0001", "1", "08", "20100101", "2511000", "MG", "4123"),              # H inativa
    estab("33333333", "0001", "1", "02", "20240101", "4711302", "MG", "4123"),              # C MEI
    estab("44444444", "0001", "1", "02", "20150101", "9602501", "MG", "4361"),              # D fora do ICP
    estab("55555555", "0001", "1", "02", "20150101", "2511000", "MG", "4089"),              # E Barbacena
]
ESTAB_2 = [
    estab("11111111", "0002", "2", "02", "20260601", "2511000", "SP", "7107"),              # A filial nova em SP
    estab("22222222", "0001", "1", "02", "20230101", "4711302", "MG", "4671", "LOJA B"),    # B varejo JF
    estab("66666666", "0001", "1", "02", "20120101", "8630501", "MG", "4123"),              # F associação
    estab("77777777", "0001", "1", "02", "20000101", "4651601", "MG", "4581"),              # G distrib. TI
    estab("12ABC345", "0001", "1", "02", "20200101", "6201501", "MG", "4123"),              # I alfanumérico
    estab("99999999", "0001", "1", "02", "20190101", "3314710", "MG", "4054"),              # J manutenção
    estab("44400001", "0001", "1", "02", "20180101", "4711302", "MG", "4123"),              # K ME
    estab("44400002", "0001", "1", "02", "20180101", "4639701", "MG", "4581"),              # L saiu do Simples, EPP
]
EMPRESAS = [
    ["11111111", "METALURGICA A LTDA", "2062", "49", "2500000,00", "05", ""],
    ["22222222", "LOJA B LTDA", "2062", "49", "100000,00", "03", ""],
    ["33333333", "FULANO 123", "2135", "50", "5000,00", "01", ""],
    ["66666666", "ASSOCIACAO F", "3999", "16", "0,00", "05", ""],
    ["77777777", "DISTRIB G LTDA", "2062", "49", "50000,00", "05", ""],
    ["12ABC345", "SOFT I LTDA", "2062", "49", "200000,00", "03", ""],
    ["44400001", "MERCADINHO K LTDA", "2062", "49", "10000,00", "01", ""],
    ["44400002", "ATACADO L LTDA", "2062", "49", "300000,00", "03", ""],
    ["99999999", "MANUTENCAO J LTDA", "2062", "49", "300000,00", "03", ""],
    ["00000001", "OUTRA EMPRESA", "2062", "49", "1,00", "01", ""],
]
SIMPLES = [
    ["11111111", "N", "20100101", "20250315", "N", "00000000", "00000000"],
    ["22222222", "S", "20230101", "00000000", "N", "00000000", "00000000"],
    ["33333333", "S", "20240101", "00000000", "S", "20240101", "00000000"],
    ["12ABC345", "S", "20200101", "00000000", "N", "00000000", "00000000"],
    ["99999999", "S", "20190101", "00000000", "N", "00000000", "00000000"],
    ["44400001", "S", "20180101", "00000000", "N", "00000000", "00000000"],
    ["44400002", "N", "20180101", "20260101", "N", "00000000", "00000000"],
]


class TestPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        d = lambda n: os.path.join(cls.dir, n)
        zip_csv(d("Municipios.zip"), MUNICIPIOS)
        zip_csv(d("Estabelecimentos0.zip"), ESTAB_1)
        zip_csv(d("Estabelecimentos1.zip"), ESTAB_2)
        zip_csv(d("Empresas0.zip"), EMPRESAS)
        zip_csv(d("Simples.zip"), SIMPLES)
        json.dump(IBGE, open(d("ibge.json"), "w"))
        cls.saida_mapa = io.StringIO()
        with redirect_stdout(cls.saida_mapa):
            etapas.cmd_mapa(d("Municipios.zip"), d("mapa.json"), d("ibge.json"))
            for i in (0, 1):
                etapas.cmd_estab(d(f"Estabelecimentos{i}.zip"), d("mapa.json"), d("work"))
            etapas.cmd_basicos(d("work"), d("basicos.txt"))
            etapas.cmd_empresas(d("Empresas0.zip"), d("basicos.txt"), d("work/empresas_0.csv.gz"))
            etapas.cmd_simples(d("Simples.zip"), d("basicos.txt"), d("work/simples.csv.gz"))
            etapas.cmd_montar(d("work"), d("mapa.json"), "2026-12", d("out"))
        with gzip.open(d("out/leads.csv.gz"), "rt", encoding="utf-8") as f:
            cls.leads = {r["cnpj_basico"]: r for r in csv.DictReader(f)}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def test_mapa_avisa_municipio_sem_correspondencia(self):
        mapa = json.load(open(os.path.join(self.dir, "mapa.json")))
        self.assertEqual(set(mapa), {"4123", "4371", "4054", "4361", "4581", "4671"})
        self.assertIn("Pingo-d'Água", self.saida_mapa.getvalue())

    def test_filtros(self):
        self.assertEqual(set(self.leads), {"11111111", "22222222", "77777777", "12ABC345", "99999999", "44400002"})

    def test_empresa_com_filial_nova_e_saida_do_simples(self):
        a = self.leads["11111111"]
        self.assertEqual((a["fila"], a["segmento"], a["n_estabelecimentos"]), ("SMB", "Manufatura", "2"))
        self.assertEqual(a["nota"], "90")          # 25 filial + 20 Simples + 20 segmento + 15 idade + 10 polo
        self.assertEqual(a["ultima_unidade"], "2026-06-01")
        self.assertEqual(a["mesorregiao"], "Metropolitana de Belo Horizonte")
        self.assertEqual(a["sede_fora_area"], "0")
        self.assertEqual(a["cnpj"], "11111111000100")

    def test_varejo_simples_vai_para_inside(self):
        b = self.leads["22222222"]
        self.assertEqual((b["fila"], b["confirmar_faturamento"]), ("Inside", "0"))
        self.assertEqual(b["nota"], "35")          # 10 segmento + 15 idade (3 anos) + 10 polo
        self.assertEqual(b["mesorregiao"], "Zona da Mata")

    def test_zona_cinzenta(self):
        g = self.leads["77777777"]
        self.assertEqual((g["fila"], g["confirmar_faturamento"]), ("Inside", "1"))
        self.assertEqual(g["subsegmento"], "Distribuidores de TI")
        self.assertEqual(g["nota"], "20")
        self.assertEqual(g["municipio"], "Itaúna")

    def test_saida_do_simples_de_epp_nao_pontua(self):
        l = self.leads["44400002"]
        self.assertNotIn("saiu do Simples", l["motivos"])
        self.assertEqual(l["nota"], "35")          # 20 segmento + 15 idade (8 anos); Itaúna não é polo

    def test_cnpj_alfanumerico_e_tecnologia(self):
        i = self.leads["12ABC345"]
        self.assertEqual((i["segmento"], i["subsegmento"]), ("Tecnologia", "Software Houses / ISVs"))

    def test_manutencao_e_servico(self):
        self.assertEqual(self.leads["99999999"]["subsegmento"], "Engenharia e Manutenção")

    def test_sql_e_resumo(self):
        out = os.path.join(self.dir, "out")
        sql = open(os.path.join(out, "carga_000.sql")).read()
        self.assertEqual(sql.count("INSERT OR REPLACE INTO leads"), 6)
        self.assertIn("DELETE FROM leads WHERE mes_base <> '2026-12'", open(os.path.join(out, "carga_zz_final.sql")).read())
        resumo = open(os.path.join(out, "resumo.md")).read()
        self.assertIn("**6 empresas**", resumo)
        self.assertIn("MEI: 1", resumo)
        self.assertIn("porte abaixo de EPP (ME ou não informado no Simples): 1", resumo)

    def test_sql_carrega_no_sqlite(self):
        import sqlite3
        out = os.path.join(self.dir, "out")
        db = sqlite3.connect(":memory:")
        mig = os.path.join(os.path.dirname(__file__), "..", "migrations")
        for n in sorted(os.listdir(mig)):
            if n.startswith("0"):
                db.executescript(open(os.path.join(mig, n)).read())
        for n in sorted(os.listdir(out)):
            if n.endswith(".sql"):
                db.executescript(open(os.path.join(out, n)).read())
        # uma empresa na lista ICP: faturamento 10-30 mi e GMO Alto -> SMB e nota + 15
        db.execute("INSERT INTO icp (cnpj_basico, cnpj, importado_em, fat_min, fat_max, gmo, bonus, dados) VALUES ('22222222','22222222000100','x',10,30,'Alto',15,'{}')")
        db.executescript(open(os.path.join(mig, "aplicar_icp.sql")).read())
        b = db.execute("select fila, nota, nota_base, icp from leads where cnpj_basico='22222222'").fetchone()
        self.assertEqual(b, ("SMB", 50, 35, 1))
        db.executescript(open(os.path.join(mig, "aplicar_icp.sql")).read())   # rodar de novo não soma de novo
        self.assertEqual(db.execute("select nota from leads where cnpj_basico='22222222'").fetchone()[0], 50)
        self.assertEqual(db.execute("select count(*) from leads").fetchone()[0], 6)
        top = db.execute("select razao_social from leads order by nota desc limit 1").fetchone()[0]
        self.assertEqual(top, "METALURGICA A LTDA")


class TestRegras(unittest.TestCase):
    def test_cnaes(self):
        c = regras.classificar_cnae
        self.assertEqual(c("1091101"), ("Manufatura", "Manufatura"))
        self.assertEqual(c("4639701"), ("Atacado/Distribuidor", "Atacado"))
        self.assertEqual(c("0111301"), ("Agro", "Agro"))
        self.assertEqual(c("6920601"), ("Serviços", "Contabilidade e Consultoria"))
        self.assertEqual(c("7732201"), ("Serviços", "Locação e Rental"))
        self.assertEqual(c("6110803"), ("Tecnologia", "Telecoms Regionais"))
        self.assertEqual(c("4930202"), ("Logística", "Transporte rodoviário de cargas"))
        self.assertEqual(c("5250804"), ("Logística", "Operadores logísticos e agenciamento de cargas"))
        self.assertEqual(c("5211701"), ("Logística", "Armazéns e centros de distribuição"))
        self.assertEqual(c("4110700"), ("Serviços", "Construção"))
        self.assertEqual(c("4321500"), ("Serviços", "Engenharia e Manutenção"))
        self.assertEqual(c("4511101"), ("Varejo", "Concessionárias e veículos"))
        self.assertEqual(c("4530701"), ("Atacado/Distribuidor", "Autopeças"))
        self.assertEqual(c("4530703"), ("Varejo", "Autopeças"))
        self.assertEqual(c("0710301"), ("Manufatura", "Mineração"))
        self.assertEqual(c("4921301"), ("Logística", "Transporte de passageiros"))
        self.assertIsNone(c("6462000"))   # holding fica fora
        self.assertIsNone(c("9602501"))
        self.assertIsNone(c("6911701"))     # advocacia não está no ICP

    def test_datas(self):
        self.assertIsNone(regras.data_rf("00000000"))
        self.assertEqual(regras.data_rf("20250315"), date(2025, 3, 15))
        self.assertEqual(regras.meses_entre(date(2025, 12, 15), date(2026, 12, 1)), 11)


if __name__ == "__main__":
    unittest.main()


class TesteSocios(unittest.TestCase):
    def test_socios_filtra_regiao_e_ordena(self):
        tmp = tempfile.mkdtemp()
        try:
            z = os.path.join(tmp, "Socios0.zip")
            zip_csv(z, [["11111111", "2", "MARIA DA SILVA", "***123456**", "22", "20150310", "", "", "", "", "5"],
                        ["11111111", "2", "JOAO PEREIRA", "***654321**", "49", "20100101", "", "", "", "", "6"],
                        ["11111111", "1", "ALFA PARTICIPACOES LTDA", "12345678000199", "48", "20180101", "", "", "", "", "0"],
                        ["99999999", "2", "FORA DA REGIAO", "***000000**", "49", "20100101", "", "", "", "", "4"]])
            b = os.path.join(tmp, "basicos.txt"); open(b, "w").write("11111111\n22222222")
            with redirect_stdout(io.StringIO()):
                etapas.cmd_socios(z, b, os.path.join(tmp, "socios_Socios0.zip.csv.gz"))
            linhas = list(etapas._gz_reader(os.path.join(tmp, "socios_Socios0.zip.csv.gz")))
            self.assertEqual(len(linhas), 3)
            self.assertNotIn("***", json.dumps(linhas))          # CPF mascarado não é guardado
            achar = lambda p: [os.path.join(tmp, "socios_Socios0.zip.csv.gz")] if p.startswith("socios") else []
            n = etapas._carga_socios(achar, [{"cnpj_basico": "11111111"}], tmp)
            self.assertEqual(n, 3)
            sql = open(os.path.join(tmp, "carga_socios_000.sql")).read()
            self.assertIn("DELETE FROM socios", sql)
            self.assertLess(sql.index("JOAO PEREIRA"), sql.index("MARIA DA SILVA"))   # sócio-administrador antes de sócio
            self.assertIn("'Sócio-administrador'", sql)
            self.assertEqual(etapas._carga_socios(lambda p: [], [{"cnpj_basico": "1"}], tmp + "/x"), 0)
        finally:
            shutil.rmtree(tmp)

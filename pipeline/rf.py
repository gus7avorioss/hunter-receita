"""Acesso aos dados abertos do CNPJ da Receita Federal.

Os arquivos ficam num compartilhamento WebDAV público, uma pasta por mês (ex.: 2026-11/).
O servidor é lento (~17 KB/s por conexão), então o download usa pedaços com Range em
paralelo, com retomada. Mais de ~60 conexões no mesmo IP faz o servidor parar de responder.
"""
import base64
import csv
import io
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from xml.etree import ElementTree as ET

BASE = os.environ.get("RF_WEBDAV", "https://arquivos.receitafederal.gov.br/public.php/webdav/")
TOKEN = os.environ.get("RF_TOKEN", "YggdBLfdninEJX9")
PEDACO = 2 * 1024 * 1024
CONEXOES = int(os.environ.get("RF_CONEXOES", "6"))


def _auth():
    return "Basic " + base64.b64encode(f"{TOKEN}:".encode()).decode()


def _req(url, method="GET", headers=None, timeout=120):
    h = {"Authorization": _auth(), "User-Agent": "prospeccao-novos/1.0"}
    h.update(headers or {})
    return urllib.request.urlopen(urllib.request.Request(url, method=method, headers=h), timeout=timeout)


def listar(pasta="", tentativas=6):
    """Lista o conteúdo de uma pasta: [(nome, tamanho_em_bytes)]. Pastas têm tamanho None.
    O servidor às vezes demora a responder quando vários jobs perguntam ao mesmo tempo,
    então tenta de novo com espera crescente antes de desistir."""
    url = BASE + pasta
    for tentativa in range(tentativas):
        try:
            with _req(url, "PROPFIND", {"Depth": "1"}) as r:
                xml = r.read()
            break
        except Exception as e:
            if tentativa == tentativas - 1:
                raise
            espera = 15 * 2 ** tentativa
            print(f"listagem da Receita falhou ({e}); nova tentativa em {espera}s", flush=True)
            time.sleep(espera)
    ns = {"d": "DAV:"}
    proprio = urllib.parse.urlparse(url).path.rstrip("/")
    itens = []
    for resp in ET.fromstring(xml).findall("d:response", ns):
        href = urllib.request.unquote(resp.findtext("d:href", "", ns))
        caminho = urllib.parse.urlparse(href).path.rstrip("/")
        nome = caminho.split("/")[-1]
        if not nome or caminho == urllib.parse.unquote(proprio):
            continue  # a própria pasta vem na resposta do PROPFIND
        tam = resp.findtext(".//d:getcontentlength", None, ns)
        itens.append((nome, int(tam) if tam else None))
    return itens


def mes_mais_recente():
    meses = sorted(n for n, t in listar() if t is None and re.fullmatch(r"\d{4}-\d{2}", n))
    if not meses:
        raise RuntimeError("Nenhuma pasta AAAA-MM encontrada no compartilhamento da Receita")
    return meses[-1]


def partes(tamanho, por_parte):
    """Divide [0, tamanho) em trechos de até por_parte bytes, alinhados ao tamanho do pedaço."""
    por_parte = max(PEDACO, por_parte // PEDACO * PEDACO)
    return [(i, min(i + por_parte, tamanho)) for i in range(0, tamanho, por_parte)]


def arquivos_do_mes(mes):
    return {n: t for n, t in listar(mes + "/") if n.lower().endswith(".zip")}


class PrazoEsgotado(RuntimeError):
    """O tempo deste job acabou; o que já foi baixado fica salvo para a próxima tentativa."""


def tamanho_remoto(url, log=print, tentativas=12, prazo=None):
    """Descobre o tamanho do arquivo pedindo só o primeiro byte (Content-Range).
    Evita a listagem da pasta (PROPFIND), que é o pedido que o servidor da Receita
    mais deixa sem resposta quando vários jobs rodam ao mesmo tempo."""
    for tentativa in range(tentativas):
        try:
            with _req(url, headers={"Range": "bytes=0-0"}, timeout=120) as r:
                faixa = r.headers.get("Content-Range", "")
                if "/" in faixa and faixa.rsplit("/", 1)[1].isdigit():
                    return int(faixa.rsplit("/", 1)[1])
                if r.status == 200 and r.headers.get("Content-Length", "").isdigit():
                    return int(r.headers["Content-Length"])
                raise IOError(f"servidor não informou o tamanho (status {r.status})")
        except Exception as e:
            if tentativa == tentativas - 1:
                raise RuntimeError(f"não consegui o tamanho de {url}: {e}")
            espera = min(15 * 2 ** tentativa, 300)
            if prazo and time.time() + espera > prazo:
                raise PrazoEsgotado(f"prazo esgotado esperando o tamanho de {url}")
            log(f"tamanho do arquivo não veio ({e}); nova tentativa em {espera}s")
            time.sleep(espera)


def baixar(mes, nome, destino, tamanho=None, log=print, prazo=None, trecho=None):
    """Baixa um arquivo em pedaços paralelos, retomando se for interrompido.
    prazo (horário em segundos, time.time()): passou dele, para de pedir pedaços novos,
    grava o progresso e levanta PrazoEsgotado, em vez de ficar horas esperando a Receita.
    trecho (inicio, fim): baixa só esses bytes do arquivo (fim exclusivo), para dividir um
    arquivo grande entre vários jobs; o destino fica com fim - inicio bytes."""
    url = f"{BASE}{mes}/{urllib.request.quote(nome)}"
    base = 0
    if trecho:
        base, fim_trecho = trecho
        tamanho = fim_trecho - base
    elif tamanho is None:
        tamanho = tamanho_remoto(url, log, prazo=prazo)
    estado = destino + ".pedacos.json"
    feitos = set(json.load(open(estado))) if os.path.exists(estado) else set()
    if not os.path.exists(destino) or os.path.getsize(destino) != tamanho:
        with open(destino, "wb") as f:
            f.truncate(tamanho)
        feitos = set()
    inicios = [i for i in range(0, tamanho, PEDACO) if i not in feitos]
    log(f"{nome}: {tamanho/1e6:.0f} MB, faltam {len(inicios)} pedaços")

    parar = threading.Event()

    def um(inicio):
        fim = min(inicio + PEDACO, tamanho) - 1
        ultimo = None
        for tentativa in range(12):
            if parar.is_set() or (prazo and time.time() > prazo):
                parar.set()
                raise PrazoEsgotado(f"{nome}: prazo do job esgotado")
            try:
                with _req(url, headers={"Range": f"bytes={base + inicio}-{base + fim}"}, timeout=300) as r:
                    dados = r.read()
                if len(dados) != fim - inicio + 1:
                    # resposta curta costuma ser uma página de erro do servidor: mostra o começo dela
                    trecho = dados[:200].decode("utf-8", "replace").replace("\n", " ")
                    raise IOError(f"pedaço incompleto ({len(dados)} bytes): {trecho}")
                with open(destino, "r+b") as f:
                    f.seek(inicio)
                    f.write(dados)
                return inicio
            except Exception as e:  # rede instável: espera e tenta de novo
                ultimo = e
                if tentativa in (2, 6):
                    log(f"  pedaço {inicio}: tentativa {tentativa + 1} falhou ({e})")
                espera = min(5 * 2 ** tentativa, 300)
                if prazo:
                    espera = max(0, min(espera, prazo - time.time()))
                time.sleep(espera)
        raise RuntimeError(f"{nome}: pedaço {inicio} falhou: {ultimo}")

    t0, n, erro = time.time(), 0, None
    with ThreadPoolExecutor(CONEXOES) as ex:
        for fut in as_completed([ex.submit(um, i) for i in inicios]):
            try:
                feitos.add(fut.result())
            except Exception as e:   # guarda o primeiro erro, deixa os outros pedaços terminarem
                parar.set()
                erro = erro or e
                continue
            n += 1
            if n % 25 == 0 or n == len(inicios):
                json.dump(sorted(feitos), open(estado, "w"))
                log(f"  {n}/{len(inicios)} pedaços, {n*PEDACO/1e6/(time.time()-t0+1e-9):.2f} MB/s")
    if erro:
        json.dump(sorted(feitos), open(estado, "w"))
        log(f"{nome}: parou com {len(feitos)} de {-(-tamanho // PEDACO)} pedaços baixados")
        raise erro
    if os.path.exists(estado):
        os.remove(estado)
    return destino


def linhas(caminho_zip):
    """Lê o CSV de dentro do zip da Receita: ';', aspas dobradas, cp1252."""
    with zipfile.ZipFile(caminho_zip) as z:
        for interno in z.namelist():
            with z.open(interno) as bruto:
                texto = io.TextIOWrapper(bruto, encoding="cp1252", errors="replace", newline="")
                limpo = (l.replace("\x00", "") for l in texto)
                yield from csv.reader(limpo, delimiter=";", quotechar='"')

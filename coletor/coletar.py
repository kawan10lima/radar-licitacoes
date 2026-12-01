"""Coletor do Radar de Licitações.

Baixa do PNCP (que recebe os dados de Compras.gov.br, BLL, BNC, Licitanet,
Licitar Digital, Portal de Compras Públicas, portais estaduais etc.):
  1. todas as contratações com prazo de proposta aberto (todas as modalidades);
  2. contratações diretas (dispensa e inexigibilidade) publicadas nos últimos N dias.

Gera site/data/<UF>.json e site/data/resumo.json.

Uso:  python coletar.py            (coleta completa)
      python coletar.py --dias 7   (janela das contratações diretas)
"""
import argparse, json, os, sys, time, unicodedata, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta

API = "https://pncp.gov.br/api/consulta/v1/contratacoes"
AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "..", "site", "data")
CACHE = os.path.join(AQUI, "cache")
MODALIDADES = range(1, 14)
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()

SEGMENTOS = [
    ("Obras e engenharia", "obra pavimenta reforma construc engenharia asfalt drenagem ponte edifica recapeamento calcamento terraplenagem saneamento"),
    ("Saúde", "medicament hospital saude odontolog laborator exame enfermagem cirurg farmac vacina clinic medic ortese protese"),
    ("Alimentação", "aliment merenda refeic hortifrut carne leite panificac lanche cesta basica genero alimenticio cafe agua mineral"),
    ("TI e telecom", "software informatica computador notebook licenca internet telefon link de dados impressora tecnologia da informacao sistema de gestao nuvem rede logica"),
    ("Veículos e combustível", "veicul combustiv pneu oleo diesel gasolina onibus transporte escolar automot ambulancia caminhao frota"),
    ("Limpeza e resíduos", "limpeza higien conservacao zeladoria coleta de lixo residuo dedetiza saneantes"),
    ("Educação, cultura e eventos", "escolar didatic uniforme evento show festa palco iluminacao sonorizacao cultural esport"),
    ("Mobiliário e equipamentos", "mobiliario moveis ar condicionado eletrodomest equipamento maquina ferramenta eletroeletr"),
    ("Mão de obra e serviços gerais", "terceiriz mao de obra vigilancia seguranca recepcion portaria apoio administrativo motorista"),
    ("Consultoria e assessoria", "consultoria assessoria auditoria capacitacao treinamento curso pericia"),
    ("Materiais de expediente e gráfica", "expediente escritorio papel grafica impresso material de consumo"),
    ("Imóveis, locação e leilão", "locacao de imovel aluguel imovel alienacao leilao"),
]
SEG_N = [(n, k.split()) for n, k in SEGMENTOS]


def sem_acento(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def segmento(obj):
    t = sem_acento(obj)
    for nome, kws in SEG_N:
        if any(k in t for k in kws):
            return nome
    return "Outros"


import threading
_lock = threading.Lock()
_ultimo = [0.0]
INTERVALO = 0.6  # segundos mínimos entre requisições (o PNCP devolve 429 se passar do limite)


def get(url, tentativas=10):
    for t in range(tentativas):
        with _lock:  # espaça as requisições entre as threads
            espera = _ultimo[0] + INTERVALO - time.time()
            if espera > 0:
                time.sleep(espera)
            _ultimo[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "radar-licitacoes/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                if r.status == 204:
                    return None
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 204:
                return None
            if e.code == 429:
                with _lock:  # pausa geral quando bate no limite
                    _ultimo[0] = time.time() + 20 * (t + 1)
                continue
            if e.code < 500:
                raise
        except Exception:
            pass
        time.sleep(4 * (t + 1))
    raise RuntimeError("falhou: " + url)


def paginas(base, rotulo):
    """Baixa todas as páginas de uma consulta, com cache em disco (retoma se cair)."""
    primeira = get(base + "&pagina=1&tamanhoPagina=50")
    if not primeira or not primeira.get("data"):
        return []
    total = primeira["totalPaginas"]
    itens = list(primeira["data"])
    print(f"  {rotulo}: {primeira['totalRegistros']} registros em {total} páginas", flush=True)

    def pag(p):
        arq = os.path.join(CACHE, f"{rotulo}_{p}.json")
        if os.path.exists(arq):
            with open(arq, encoding="utf-8") as f:
                return json.load(f)
        r = get(base + f"&pagina={p}&tamanhoPagina=50")
        d = (r or {}).get("data", [])
        with open(arq, "w", encoding="utf-8") as f:
            json.dump(d, f)
        return d

    faltando = list(range(2, total + 1))
    for rodada in range(3):  # repete as páginas que falharam
        perdidas = []
        with ThreadPoolExecutor(6) as ex:
            futs = {ex.submit(pag, p): p for p in faltando}
            for i, fu in enumerate(as_completed(futs), 1):
                try:
                    itens += fu.result()
                except Exception:
                    perdidas.append(futs[fu])
                if i % 25 == 0:
                    print(f"   {rotulo}: {i}/{len(faltando)}", flush=True)
        if not perdidas:
            break
        print(f"   {rotulo}: {len(perdidas)} páginas falharam, tentando de novo", flush=True)
        time.sleep(30)
        faltando = perdidas
    else:
        print(f"   {rotulo}: {len(perdidas)} páginas não vieram", flush=True)
    return itens


def enxuto(i, tipo):
    o, u = i.get("orgaoEntidade") or {}, i.get("unidadeOrgao") or {}
    info = (i.get("informacaoComplementar") or "")[:600]
    link = i.get("linkSistemaOrigem") or ""
    return {
        "id": i.get("numeroControlePNCP"), "cnpj": o.get("cnpj"), "ano": i.get("anoCompra"), "seq": i.get("sequencialCompra"),
        "num": i.get("numeroCompra"), "proc": i.get("processo"), "obj": i.get("objetoCompra"),
        "org": o.get("razaoSocial"), "esf": o.get("esferaId") or "N", "pod": o.get("poderId"),
        "uni": u.get("nomeUnidade"), "cuni": u.get("codigoUnidade"), "mun": u.get("municipioNome"), "ibge": u.get("codigoIbge"), "uf": u.get("ufSigla"),
        "mod": i.get("modalidadeNome"), "disp": i.get("modoDisputaNome"), "inst": i.get("tipoInstrumentoConvocatorioNome"),
        "srp": bool(i.get("srp")), "val": i.get("valorTotalEstimado"), "pub": i.get("dataPublicacaoPncp"),
        "abe": i.get("dataAberturaProposta"), "enc": i.get("dataEncerramentoProposta"), "atu": i.get("dataAtualizacaoGlobal") or i.get("dataAtualizacao"),
        "portal": i.get("usuarioNome"), "link": link if link.startswith("http") else None,
        "amp": (i.get("amparoLegal") or {}).get("nome"), "sit": i.get("situacaoCompraNome"), "info": info or None,
        "seg": segmento(i.get("objetoCompra")), "tipo": tipo,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=7, help="janela das contratações diretas")
    a = ap.parse_args()
    os.makedirs(SAIDA, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    # limpa cache com mais de 18 h (de coletas anteriores); o resto permite retomar se cair
    hoje = date.today().strftime("%Y%m%d")
    for f in os.listdir(CACHE):
        p = os.path.join(CACHE, f)
        if time.time() - os.path.getmtime(p) > 18 * 3600:
            os.remove(p)

    todos = {}
    print("1/2 Contratações com propostas abertas (todas as modalidades)", flush=True)
    for m in MODALIDADES:
        try:
            for i in paginas(f"{API}/proposta?dataFinal=20301231&codigoModalidadeContratacao={m}", f"aberta_m{m}"):
                todos[i["numeroControlePNCP"]] = enxuto(i, "aberta")
        except Exception as e:
            print(f"  modalidade {m} falhou: {e}", flush=True)

    print(f"2/2 Contratações diretas dos últimos {a.dias} dias", flush=True)
    ini = (date.today() - timedelta(days=a.dias)).strftime("%Y%m%d")
    for m in (8, 9):
        try:
            for i in paginas(f"{API}/publicacao?dataInicial={ini}&dataFinal={hoje}&codigoModalidadeContratacao={m}", f"direta_m{m}_{ini}"):
                if i["numeroControlePNCP"] not in todos:
                    todos[i["numeroControlePNCP"]] = enxuto(i, "direta")
        except Exception as e:
            print(f"  diretas modalidade {m} falhou: {e}", flush=True)

    por_uf = {uf: [] for uf in UFS}
    for r in todos.values():
        if r["uf"] in por_uf:
            por_uf[r["uf"]].append(r)
    resumo = {"geradoEm": datetime.now().isoformat(timespec="minutes"), "total": 0, "ufs": {}}
    for uf, lst in por_uf.items():
        lst.sort(key=lambda r: r["pub"] or "", reverse=True)
        with open(os.path.join(SAIDA, f"{uf}.json"), "w", encoding="utf-8") as f:
            json.dump(lst, f, ensure_ascii=False, separators=(",", ":"))
        abertas = sum(1 for r in lst if r["tipo"] == "aberta")
        resumo["ufs"][uf] = {"abertas": abertas, "diretas": len(lst) - abertas, "valor": round(sum(r["val"] or 0 for r in lst if r["tipo"] == "aberta"))}
        resumo["total"] += abertas
    with open(os.path.join(SAIDA, "resumo.json"), "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False)
    print(f"Pronto: {resumo['total']} abertas, {len(todos) - resumo['total']} diretas. Arquivos em {os.path.abspath(SAIDA)}", flush=True)


if __name__ == "__main__":
    sys.exit(main())

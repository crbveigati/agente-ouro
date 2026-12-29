#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dados de mercado para os agentes Forex · só biblioteca padrão do Python 3.8+.

Carlos Veiga · @ocarlosveiga · Prompt responde. Agente trabalha.

Fontes públicas usadas:
  - Yahoo Finance (API pública de gráfico): preços de pares, DXY, ouro futuro COMEX, VIX, S&P 500, juros de 10 anos.
  - CFTC: relatório COT (Commitments of Traders), legado para moedas e desagregado para o ouro.
  - Tesouro dos EUA (home.treasury.gov): curva de juros nominais e reais (TIPS).

Todo número sai com fonte e horário em America/Sao_Paulo. Se a fonte falhar, o campo sai como "não encontrado".
Nada é inventado.

Comandos:
  python scripts/mercado.py cotacoes [EURUSD USDJPY GBPUSD DXY OURO VIX SPX US10Y ...]
  python scripts/mercado.py tecnico EURUSD [GBPUSD ...] [--intervalo 1d|1h]
  python scripts/mercado.py ouro
  python scripts/mercado.py juros-eua
  python scripts/mercado.py cot [--semanas 52]
  python scripts/mercado.py semana            (variação da semana dos majors, DXY e ouro)
  python scripts/mercado.py historico EURUSD --saida dados/eurusd.csv [--intervalo 1d] [--periodo 2y]
  python scripts/mercado.py --teste
"""
import argparse
import csv
import io
import json
import math
import os
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone, timedelta

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Sao_Paulo")
except Exception:  # pragma: no cover
    TZ = timezone(timedelta(hours=-3))

RODAPE = "Conteúdo educacional. Não é recomendação individual de investimento."
ASSINATURA = "Carlos Veiga · @ocarlosveiga · Prompt responde. Agente trabalha."
UA = {"User-Agent": "Mozilla/5.0 (compatible; agentes-forex-ocarlosveiga/1.0)"}

SIMBOLOS = {
    "EURUSD": "EURUSD=X", "USDJPY": "USDJPY=X", "GBPUSD": "GBPUSD=X", "USDCHF": "USDCHF=X",
    "AUDUSD": "AUDUSD=X", "USDCAD": "USDCAD=X", "NZDUSD": "NZDUSD=X", "EURJPY": "EURJPY=X",
    "GBPJPY": "GBPJPY=X", "EURGBP": "EURGBP=X", "USDBRL": "USDBRL=X",
    "DXY": "DX-Y.NYB", "OURO": "GC=F", "XAUUSD": "GC=F", "VIX": "^VIX", "SPX": "^GSPC",
    "SP500": "^GSPC", "US10Y": "^TNX", "US02Y": "2YY=F",
}
NOMES = {"DXY": "Índice do dólar (DXY)", "OURO": "Ouro futuro COMEX (GC=F)", "XAUUSD": "Ouro futuro COMEX (GC=F)",
         "VIX": "VIX", "SPX": "S&P 500", "SP500": "S&P 500", "US10Y": "Juro de 10 anos dos EUA"}


def agora_brt():
    return datetime.now(timezone.utc).astimezone(TZ)


def fmt_dt(ts):
    if ts is None:
        return "horário não informado"
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(TZ).strftime("%d/%m/%Y %H:%M") + " BRT"


def casas_de(nome):
    n = nome.upper()
    if "JPY" in n:
        return 3
    if n in ("DXY", "OURO", "XAUUSD", "VIX", "SPX", "SP500", "US10Y"):
        return 2
    return 5 if n.endswith("=X") or len(n) == 6 else 2


def fmt(x, casas=2, sinal=False):
    if x is None:
        return "não encontrado"
    s = f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if sinal and x > 0:
        s = "+" + s
    return s


def baixar(url, timeout=25, binario=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dados = r.read()
    return dados if binario else dados.decode("utf-8", errors="replace")


def simbolo(nome):
    n = nome.upper().replace("/", "").replace("-", "")
    return n, SIMBOLOS.get(n, n if "=" in nome or nome.startswith("^") else f"{n}=X")


def yahoo(nome, intervalo="1d", periodo="1y"):
    n, s = simbolo(nome)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(s)}?interval={intervalo}&range={periodo}"
    d = json.loads(baixar(url))
    res = (d.get("chart") or {}).get("result")
    if not res:
        raise RuntimeError(f"sem dados para {s}")
    r = res[0]
    q = r["indicators"]["quote"][0]
    barras = []
    for i, t in enumerate(r.get("timestamp") or []):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c):
            continue
        barras.append({"t": t, "o": o, "h": h, "l": l, "c": c})
    return {"nome": n, "simbolo": s, "meta": r["meta"], "barras": barras, "url": url}


# ------------------------------------------------------------------ indicadores
def sma(vals, n):
    if len(vals) < n:
        return None
    return sum(vals[-n:]) / n


def atr(barras, n=14):
    if len(barras) < n + 1:
        return None
    trs = []
    for i in range(1, len(barras)):
        h, l, pc = barras[i]["h"], barras[i]["l"], barras[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    # Wilder
    a = sum(trs[:n]) / n
    for tr in trs[n:]:
        a = (a * (n - 1) + tr) / n
    return a


def rsi(vals, n=14):
    if len(vals) < n + 1:
        return None
    ganhos, perdas = [], []
    for i in range(1, len(vals)):
        d = vals[i] - vals[i - 1]
        ganhos.append(max(d, 0))
        perdas.append(max(-d, 0))
    g = sum(ganhos[:n]) / n
    p = sum(perdas[:n]) / n
    for i in range(n, len(ganhos)):
        g = (g * (n - 1) + ganhos[i]) / n
        p = (p * (n - 1) + perdas[i]) / n
    if p == 0:
        return 100.0
    return 100 - 100 / (1 + g / p)


def tamanho_pip(nome):
    n = nome.upper()
    if n in ("OURO", "XAUUSD"):
        return 0.01
    if "JPY" in n:
        return 0.01
    if n in ("DXY", "VIX", "SPX", "SP500", "US10Y"):
        return None
    return 0.0001


def tendencia(preco, m50, m200):
    if m50 is None or m200 is None:
        return "indefinida (histórico curto)"
    if preco > m50 > m200:
        return "alta"
    if preco < m50 < m200:
        return "baixa"
    return "lateral / transição"


def var_pct(a, b):
    if a is None or b in (None, 0):
        return None
    return (a / b - 1) * 100


# ------------------------------------------------------------------ comandos
def cabecalho(titulo, exemplo=False):
    L = [f"# {titulo}" + (" · EXEMPLO" if exemplo else ""), "", f"*{ASSINATURA}*", ""]
    if exemplo:
        L += ["> **EXEMPLO** com dados de amostra. Não são dados de mercado.", ""]
    L += [f"Gerado em {agora_brt().strftime('%d/%m/%Y %H:%M')} (horário de Brasília).", ""]
    return L


def rodape(L, perguntas):
    L += ["", "## O que observar a seguir", ""]
    for i, p in enumerate(perguntas, 1):
        L.append(f"{i}. {p}")
    L += ["", "---", "", RODAPE, "", f"**{ASSINATURA}**", ""]
    return "\n".join(L)


def cmd_cotacoes(nomes):
    nomes = nomes or ["EURUSD", "USDJPY", "GBPUSD", "DXY", "OURO", "VIX", "SPX", "US10Y"]
    L = cabecalho("💱 Cotações · fonte pública")
    L += ["| Ativo | Último | Fechamento anterior | Variação | Máx. do dia | Mín. do dia | Horário do dado | Fonte |",
          "|---|---|---|---|---|---|---|---|"]
    for nome in nomes:
        try:
            d = yahoo(nome, "1d", "5d")
            m = d["meta"]
            b = d["barras"]
            ult = m.get("regularMarketPrice", b[-1]["c"] if b else None)
            ant = b[-2]["c"] if len(b) >= 2 else None
            c = casas_de(d["nome"])
            v = var_pct(ult, ant)
            hi, lo = m.get('regularMarketDayHigh'), m.get('regularMarketDayLow')
            hi = hi or None
            lo = lo or None
            L.append(f"| {NOMES.get(d['nome'], d['nome'])} | {fmt(ult, c)} | {fmt(ant, c)} | "
                     f"{fmt(v, 2, True) + '%' if v is not None else 'não encontrado'} | {fmt(hi, c)} | "
                     f"{fmt(lo, c)} | {fmt_dt(m.get('regularMarketTime'))} | Yahoo Finance ({d['simbolo']}) |")
        except Exception as e:
            L.append(f"| {nome.upper()} | não encontrado | não encontrado | não encontrado | não encontrado | não encontrado | — | falha ao buscar: {type(e).__name__} |")
    L += ["", "*O ouro vem do futuro COMEX (GC=F), que pode diferir alguns dólares do XAUUSD à vista. A variação compara com o fechamento diário anterior da fonte.*"]
    return rodape(L, ["Qual ativo se mexeu mais desde o fechamento anterior?",
                      "O dólar (DXY) e o ouro estão andando em direções opostas, como costuma acontecer?",
                      "Há evento de alto impacto hoje que pode mudar esse quadro?"])


def analise_tecnica(nome, intervalo="1d"):
    periodo = "2y" if intervalo in ("1d", "1wk") else "1mo"
    d = yahoo(nome, intervalo, periodo)
    b = d["barras"]
    fech = [x["c"] for x in b]
    if not fech:
        raise RuntimeError("sem barras")
    preco = d["meta"].get("regularMarketPrice", fech[-1])
    m20, m50, m200 = sma(fech, 20), sma(fech, 50), sma(fech, 200)
    a = atr(b, 14)
    pip = tamanho_pip(d["nome"])
    ult20 = b[-20:]
    return {
        "nome": d["nome"], "simbolo": d["simbolo"], "preco": preco, "m20": m20, "m50": m50, "m200": m200,
        "atr": a, "atr_pips": (a / pip) if (a is not None and pip) else None,
        "max20": max(x["h"] for x in ult20), "min20": min(x["l"] for x in ult20),
        "rsi": rsi(fech, 14), "tend": tendencia(preco, m50, m200),
        "hora": d["meta"].get("regularMarketTime"), "n": len(b),
        "var5": var_pct(fech[-1], fech[-6]) if len(fech) >= 6 else None,
        "fech": fech, "barras": b,
    }


def cmd_tecnico(nomes, intervalo="1d"):
    nomes = nomes or ["EURUSD", "USDJPY", "GBPUSD"]
    L = cabecalho(f"📊 Leitura técnica · gráfico {'diário' if intervalo == '1d' else intervalo}")
    L += ["| Par | Último | MM20 | MM50 | MM200 | Tendência | Máx. 20 | Mín. 20 | ATR14 | ATR em pips | RSI14 | Var. 5 barras | Horário do dado |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for nome in nomes:
        try:
            t = analise_tecnica(nome, intervalo)
            c = casas_de(t["nome"])
            L.append(f"| {NOMES.get(t['nome'], t['nome'])} | {fmt(t['preco'], c)} | {fmt(t['m20'], c)} | {fmt(t['m50'], c)} | {fmt(t['m200'], c)} | "
                     f"{t['tend']} | {fmt(t['max20'], c)} | {fmt(t['min20'], c)} | {fmt(t['atr'], c)} | {fmt(t['atr_pips'], 1)} | "
                     f"{fmt(t['rsi'], 1)} | {fmt(t['var5'], 2, True) + '%' if t['var5'] is not None else 'não encontrado'} | {fmt_dt(t['hora'])} |")
        except Exception as e:
            L.append(f"| {nome.upper()} | não encontrado | | | | | | | | | | | falha: {type(e).__name__} |")
    L += ["", "Fonte: Yahoo Finance (API pública de gráfico). Tendência: **alta** se preço > MM50 > MM200; **baixa** se preço < MM50 < MM200; senão **lateral / transição**.",
          "Máx. 20 e Mín. 20 = maior máxima e menor mínima das últimas 20 barras (níveis de atenção, não ordens). ATR14 pelo método de Wilder. Pip do ouro = US$ 0,01."]
    return rodape(L, ["A tendência do diário concorda com a do gráfico de 4 horas?",
                      "O preço está perto da máxima ou da mínima de 20 barras?",
                      "O ATR em pips é compatível com o stop que você pretende usar?"])


def fechamentos_mensais(nome):
    d = yahoo(nome, "1mo", "10y")
    return d


def cmd_ouro():
    L = cabecalho("🥇 Painel do ouro · dados")
    L += ["| Item | Valor | Referência | Leitura | Fonte / horário |", "|---|---|---|---|---|"]
    # preço e média de 10 meses
    try:
        d = yahoo("OURO", "1d", "5d")
        preco = d["meta"].get("regularMarketPrice")
        L.append(f"| Preço do ouro (futuro COMEX) | {fmt(preco, 2)} | — | — | Yahoo Finance (GC=F) · {fmt_dt(d['meta'].get('regularMarketTime'))} |")
    except Exception as e:
        preco = None
        L.append(f"| Preço do ouro | não encontrado | — | — | falha: {type(e).__name__} |")
    try:
        m = yahoo("OURO", "1mo", "10y")
        barras = m["barras"]
        agora = agora_brt()
        fechados = []
        for x in barras:
            dt = datetime.fromtimestamp(x["t"], timezone.utc)
            if (dt.year, dt.month) < (agora.year, agora.month):
                fechados.append(x["c"])
        mm10 = sum(fechados[-10:]) / 10 if len(fechados) >= 10 else None
        if mm10 and preco:
            dist = (preco / mm10 - 1) * 100
            leitura = "acima da média de 10 meses (tendência de alta pelo modelo)" if preco > mm10 else "abaixo da média de 10 meses (tendência de baixa pelo modelo)"
        else:
            dist, leitura = None, "não encontrado"
        L.append(f"| Média dos últimos 10 fechamentos mensais | {fmt(mm10, 2)} | distância {fmt(dist, 2, True) + '%' if dist is not None else 'não encontrado'} | {leitura} | Yahoo Finance (GC=F, mensal) |")
    except Exception as e:
        L.append(f"| Média de 10 meses | não encontrado | — | — | falha: {type(e).__name__} |")
    try:
        t = analise_tecnica("OURO", "1d")
        L.append(f"| MM50 / MM200 diárias | {fmt(t['m50'], 2)} / {fmt(t['m200'], 2)} | tendência {t['tend']} | máx. 20: {fmt(t['max20'], 2)} · mín. 20: {fmt(t['min20'], 2)} | Yahoo Finance (GC=F) |")
        L.append(f"| ATR14 diário | {fmt(t['atr'], 2)} USD | {fmt(t['atr'], 0)} dólares de oscilação média por dia | volatilidade média | Yahoo Finance (GC=F) |")
    except Exception as e:
        L.append(f"| Médias diárias | não encontrado | — | — | falha: {type(e).__name__} |")
    try:
        dx = yahoo("DXY", "1d", "3mo")
        f = [x["c"] for x in dx["barras"]]
        L.append(f"| DXY | {fmt(dx['meta'].get('regularMarketPrice'), 2)} | MM50 {fmt(sma(f, 50), 2)} | {'dólar acima da MM50' if sma(f, 50) and dx['meta'].get('regularMarketPrice', 0) > sma(f, 50) else 'dólar abaixo da MM50'} | Yahoo Finance (DX-Y.NYB) · {fmt_dt(dx['meta'].get('regularMarketTime'))} |")
    except Exception as e:
        L.append(f"| DXY | não encontrado | — | — | falha: {type(e).__name__} |")
    # juros reais
    try:
        reais = tesouro("daily_treasury_real_yield_curve")
        ult = reais[0]
        ant = reais[min(21, len(reais) - 1)]
        v10 = float(ult["10 YR"])
        v10a = float(ant["10 YR"])
        L.append(f"| Juro real de 10 anos (TIPS) | {fmt(v10, 2)}% | {fmt(v10a, 2)}% em {ant['Date']} | {'subindo' if v10 > v10a else 'caindo' if v10 < v10a else 'estável'} em ~1 mês | Tesouro dos EUA · {ult['Date']} |")
    except Exception as e:
        L.append(f"| Juro real de 10 anos (TIPS) | não encontrado | — | — | falha: {type(e).__name__} |")
    L += ["", "*Modelo de Meb Faber: preço acima da média de 10 meses = tendência de alta; abaixo = tendência de baixa. É uma regra de tendência, não uma previsão.*",
          "*Relação histórica comum: juro real subindo e dólar forte costumam pesar sobre o ouro; juro real caindo e busca por proteção costumam ajudar. Nem sempre vale no curto prazo.*"]
    return rodape(L, ["O ouro está acima ou abaixo da média de 10 meses?",
                      "O juro real de 10 anos está subindo ou caindo no último mês?",
                      "Quais eventos dos EUA (CPI, FOMC, payroll) estão na agenda desta semana?"])


def tesouro(tipo):
    ano = agora_brt().year
    linhas = []
    for a in (ano, ano - 1):
        url = (f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{a}/all"
               f"?type={tipo}&field_tdr_date_value={a}&page&_format=csv")
        try:
            txt = baixar(url)
            linhas += list(csv.DictReader(io.StringIO(txt)))
        except Exception:
            pass
    if not linhas:
        raise RuntimeError("Tesouro dos EUA indisponível")
    linhas.sort(key=lambda r: datetime.strptime(r["Date"], "%m/%d/%Y"), reverse=True)
    return linhas


def cmd_juros_eua():
    L = cabecalho("🏦 Juros de mercado dos EUA · Tesouro")
    L += ["| Série | Último | 1 mês antes | Variação (p.p.) | Data | Fonte |", "|---|---|---|---|---|---|"]
    for tipo, cols, rotulo in [("daily_treasury_yield_curve", ["2 Yr", "10 Yr"], "nominal"),
                               ("daily_treasury_real_yield_curve", ["10 YR"], "real (TIPS)")]:
        try:
            s = tesouro(tipo)
            ult, ant = s[0], s[min(21, len(s) - 1)]
            for c in cols:
                v, va = float(ult[c]), float(ant[c])
                L.append(f"| Juro {rotulo} {c.replace(' YR', ' anos').replace(' Yr', ' anos')} | {fmt(v, 2)}% | {fmt(va, 2)}% ({ant['Date']}) | {fmt(v - va, 2, True)} | {ult['Date']} | Tesouro dos EUA |")
        except Exception as e:
            L.append(f"| Juros {rotulo} | não encontrado | — | — | — | falha: {type(e).__name__} |")
    L += ["", "*São juros de títulos do Tesouro, não a taxa básica do FED. A taxa do FED precisa ser lida no site do Federal Reserve.*"]
    return rodape(L, ["Os juros longos dos EUA estão subindo ou caindo?",
                      "O juro real está acompanhando o nominal?",
                      "Como isso conversa com o dólar e com o ouro hoje?"])


# ------------------------------------------------------------------ COT
COT_MOEDAS = {
    "EURO FX - CHICAGO MERCANTILE EXCHANGE": "EUR",
    "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE": "JPY",
    "BRITISH POUND - CHICAGO MERCANTILE EXCHANGE": "GBP",
    "SWISS FRANC - CHICAGO MERCANTILE EXCHANGE": "CHF",
    "CANADIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE": "CAD",
    "AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE": "AUD",
    "NZ DOLLAR - CHICAGO MERCANTILE EXCHANGE": "NZD",
    "MEXICAN PESO - CHICAGO MERCANTILE EXCHANGE": "MXN",
    "BRAZILIAN REAL - CHICAGO MERCANTILE EXCHANGE": "BRL",
    "USD INDEX - ICE FUTURES U.S.": "DXY (USD Index)",
}


def _zip_csv(url):
    z = zipfile.ZipFile(io.BytesIO(baixar(url, timeout=60, binario=True)))
    nome = z.namelist()[0]
    return z.read(nome).decode("utf-8", errors="replace")


def historico_cot_legado(anos):
    linhas = []
    for a in anos:
        try:
            txt = _zip_csv(f"https://www.cftc.gov/files/dea/history/deacot{a}.zip")
        except Exception:
            continue
        for r in csv.reader(io.StringIO(txt)):
            if len(r) < 13:
                continue
            nome = r[0].strip()
            if nome in COT_MOEDAS:
                try:
                    linhas.append({"mercado": COT_MOEDAS[nome], "data": r[2].strip(),
                                   "nc_long": int(r[8]), "nc_short": int(r[9]),
                                   "c_long": int(r[11]), "c_short": int(r[12]), "oi": int(r[7])})
                except ValueError:
                    continue
    return linhas


def historico_cot_ouro(anos):
    linhas = []
    for a in anos:
        try:
            txt = _zip_csv(f"https://www.cftc.gov/files/dea/history/fut_disagg_txt_{a}.zip")
        except Exception:
            continue
        rd = csv.reader(io.StringIO(txt))
        cab = next(rd, None)
        if not cab:
            continue
        idx = {c.strip(): i for i, c in enumerate(cab)}
        for r in rd:
            if r and r[0].strip() == "GOLD - COMMODITY EXCHANGE INC.":
                try:
                    linhas.append({"mercado": "OURO (managed money)", "data": r[idx["Report_Date_as_YYYY-MM-DD"]].strip(),
                                   "nc_long": int(r[idx["M_Money_Positions_Long_All"]]), "nc_short": int(r[idx["M_Money_Positions_Short_All"]]),
                                   "c_long": int(r[idx["Prod_Merc_Positions_Long_All"]]), "c_short": int(r[idx["Prod_Merc_Positions_Short_All"]]),
                                   "oi": int(r[idx["Open_Interest_All"]])})
                except (ValueError, KeyError):
                    continue
    return linhas


def percentil(serie, valor):
    if not serie:
        return None
    abaixo = sum(1 for x in serie if x <= valor)
    return abaixo / len(serie) * 100


def cmd_cot(semanas=52):
    ano = agora_brt().year
    anos = [ano, ano - 1, ano - 2]
    L = cabecalho("🧭 Sentimento · COT da CFTC")
    dados = historico_cot_legado(anos) + historico_cot_ouro(anos)
    if not dados:
        L.append("não encontrado: não consegui baixar o histórico do COT da CFTC.")
        return rodape(L, ["A CFTC está acessível?", "Tente de novo mais tarde.", "Confira o relatório direto em cftc.gov."])
    por = {}
    for d in dados:
        por.setdefault(d["mercado"], {})[d["data"]] = d
    L += ["| Mercado | Data do relatório | Não comerciais líquido | Variação na semana | Comerciais líquido | Percentil 52 sem. | Leitura |",
          "|---|---|---|---|---|---|---|"]
    ordem = ["EUR", "JPY", "GBP", "CHF", "CAD", "AUD", "NZD", "MXN", "BRL", "DXY (USD Index)", "OURO (managed money)"]
    data_ref = None
    for m in ordem:
        if m not in por:
            L.append(f"| {m} | não encontrado | | | | | |")
            continue
        serie = [por[m][k] for k in sorted(por[m])]
        ult = serie[-1]
        ant = serie[-2] if len(serie) > 1 else None
        data_ref = max(data_ref or ult["data"], ult["data"])
        nc = ult["nc_long"] - ult["nc_short"]
        nc_ant = (ant["nc_long"] - ant["nc_short"]) if ant else None
        c = ult["c_long"] - ult["c_short"]
        janela = [x["nc_long"] - x["nc_short"] for x in serie[-semanas:]]
        p = percentil(janela, nc)
        if p is None:
            leitura = "não encontrado"
        elif p >= 90:
            leitura = "extremo comprado" if nc > 0 else "topo de 52 semanas, mas ainda vendido líquido"
        elif p <= 10:
            leitura = "extremo vendido" if nc < 0 else "fundo de 52 semanas, mas ainda comprado líquido"
        elif p >= 75:
            leitura = "perto do topo de 52 semanas" + (" (comprado)" if nc > 0 else " (menos vendido)")
        elif p <= 25:
            leitura = "perto do fundo de 52 semanas" + (" (vendido)" if nc < 0 else " (menos comprado)")
        else:
            leitura = "faixa normal"
        var = (nc - nc_ant) if nc_ant is not None else None
        L.append(f"| {m} | {ult['data']} | {fmt(nc, 0, True)} | {fmt(var, 0, True)} | {fmt(c, 0, True)} | {fmt(p, 0)} | {leitura} |")
    L += ["", "Fonte: CFTC, relatório COT de futuros (legado para moedas e índice do dólar; desagregado para o ouro, usando *managed money* como especuladores e *producer/merchant* como comerciais).",
          "Posição líquida = comprados − vendidos, em contratos. Percentil = posição da leitura atual dentro das últimas " + str(semanas) + " semanas. Extremo ≥ 90 ou ≤ 10.",
          "O COT mostra posições de terça-feira e é publicado na sexta-feira. As posições são em futuros da moeda contra o dólar: líquido comprado em EUR = aposta na alta do euro contra o dólar.",
          "*Extremo de posicionamento não é sinal de reversão garantida: é um ponto de atenção.*"]
    return rodape(L, ["Alguma moeda está em extremo comprado ou vendido?",
                      "A variação da semana reforça ou reduz esse posicionamento?",
                      "O posicionamento concorda com o viés macro dos juros?"])


def cmd_semana():
    L = cabecalho("📅 Semana · variação dos majors, DXY e ouro")
    L += ["| Ativo | Fechamento de ~5 pregões atrás | Último | Variação na semana | Máx. da semana | Mín. da semana | Horário do dado |",
          "|---|---|---|---|---|---|---|"]
    for nome in ["EURUSD", "USDJPY", "GBPUSD", "DXY", "OURO"]:
        try:
            d = yahoo(nome, "1d", "1mo")
            b = d["barras"]
            c = casas_de(d["nome"])
            ref = b[-6]["c"] if len(b) >= 6 else None
            ult = d["meta"].get("regularMarketPrice", b[-1]["c"])
            janela = b[-5:]
            v = var_pct(ult, ref)
            L.append(f"| {NOMES.get(d['nome'], d['nome'])} | {fmt(ref, c)} | {fmt(ult, c)} | {fmt(v, 2, True) + '%' if v is not None else 'não encontrado'} | "
                     f"{fmt(max(x['h'] for x in janela), c)} | {fmt(min(x['l'] for x in janela), c)} | {fmt_dt(d['meta'].get('regularMarketTime'))} |")
        except Exception as e:
            L.append(f"| {nome} | não encontrado | não encontrado | não encontrado | | | falha: {type(e).__name__} |")
    L += ["", "Fonte: Yahoo Finance. A semana compara o último preço com o fechamento de 5 pregões antes."]
    return rodape(L, ["Qual major mais andou na semana?", "O movimento combina com o DXY?", "O que vem na agenda da próxima semana?"])


def cmd_historico(nome, saida, intervalo="1d", periodo="2y"):
    d = yahoo(nome, intervalo, periodo)
    os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
    with open(saida, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["data", "abertura", "maxima", "minima", "fechamento"])
        for x in d["barras"]:
            dt = datetime.fromtimestamp(x["t"], timezone.utc).astimezone(TZ)
            w.writerow([dt.strftime("%Y-%m-%d %H:%M"), f"{x['o']:.6f}", f"{x['h']:.6f}", f"{x['l']:.6f}", f"{x['c']:.6f}"])
    print(f"{len(d['barras'])} barras de {d['nome']} ({d['simbolo']}) salvas em {saida}. Fonte: Yahoo Finance · baixado em {agora_brt().strftime('%d/%m/%Y %H:%M')} BRT.")
    return 0


# ------------------------------------------------------------------ testes
def testes():
    falhas = 0
    total = 0

    def checa(nome, cond, detalhe=""):
        nonlocal falhas, total
        total += 1
        print(("OK   " if cond else "FALHA") + f" {nome} {detalhe}")
        if not cond:
            falhas += 1

    # indicadores com série conhecida
    vals = [float(i) for i in range(1, 31)]
    checa("SMA 10", abs(sma(vals, 10) - 25.5) < 1e-9, sma(vals, 10))
    checa("SMA curto demais", sma(vals, 40) is None)
    checa("RSI só altas = 100", rsi(vals, 14) == 100.0)
    barras = [{"h": 10, "l": 8, "c": 9}] * 20
    checa("ATR constante = 2", abs(atr(barras, 14) - 2) < 1e-9, atr(barras, 14))
    checa("tendência alta", tendencia(3, 2, 1) == "alta")
    checa("tendência baixa", tendencia(1, 2, 3) == "baixa")
    checa("tendência lateral", tendencia(2, 3, 1) == "lateral / transição")
    checa("percentil", percentil([1, 2, 3, 4], 3) == 75.0)
    checa("pip JPY", tamanho_pip("USDJPY") == 0.01)
    checa("pip ouro", tamanho_pip("OURO") == 0.01)
    checa("formato BR", fmt(1234.5, 2) == "1.234,50" and fmt(1.2, 2, True) == "+1,20")

    # rede (se disponível)
    try:
        d = yahoo("EURUSD", "1d", "1mo")
        checa("Yahoo EURUSD", len(d["barras"]) > 5 and d["meta"].get("regularMarketPrice"), d["meta"].get("regularMarketPrice"))
    except Exception as e:
        print(f"AVISO rede Yahoo indisponível: {e}")
    try:
        h = historico_cot_legado([agora_brt().year])
        checa("COT legado", any(x["mercado"] == "EUR" for x in h), f"{len(h)} linhas")
        o = historico_cot_ouro([agora_brt().year])
        checa("COT ouro", len(o) > 10, f"{len(o)} linhas")
    except Exception as e:
        print(f"AVISO rede CFTC indisponível: {e}")
    try:
        t = tesouro("daily_treasury_real_yield_curve")
        checa("Tesouro juros reais", len(t) > 10 and "10 YR" in t[0], t[0]["Date"])
    except Exception as e:
        print(f"AVISO Tesouro indisponível: {e}")
    print(f"\n{total - falhas}/{total} testes passaram.")
    return 0 if falhas == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Dados de mercado dos agentes Forex")
    ap.add_argument("comando", nargs="?", default="cotacoes")
    ap.add_argument("ativos", nargs="*")
    ap.add_argument("--intervalo", default="1d")
    ap.add_argument("--periodo", default="2y")
    ap.add_argument("--saida")
    ap.add_argument("--semanas", type=int, default=52)
    ap.add_argument("--salvar", action="store_true")
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args(argv)
    if a.teste:
        return testes()
    c = a.comando.lower()
    if c == "cotacoes":
        out = cmd_cotacoes(a.ativos)
    elif c == "tecnico":
        out = cmd_tecnico(a.ativos, a.intervalo)
    elif c == "ouro":
        out = cmd_ouro()
    elif c in ("juros-eua", "juros"):
        out = cmd_juros_eua()
    elif c == "cot":
        out = cmd_cot(a.semanas)
    elif c == "semana":
        out = cmd_semana()
    elif c == "historico":
        if not a.ativos:
            print("Informe o ativo, ex.: historico EURUSD --saida dados/eurusd.csv")
            return 2
        nome = a.ativos[0]
        saida = a.saida or f"dados/{nome.lower()}-{a.intervalo}.csv"
        return cmd_historico(nome, saida, a.intervalo, a.periodo)
    else:
        print(f"Comando desconhecido: {c}")
        return 2
    print(out)
    if a.salvar:
        os.makedirs("relatorios", exist_ok=True)
        nome = f"relatorios/dados-{c}-{datetime.now().strftime('%Y%m%d-%H%M')}.md"
        with open(nome, "w", encoding="utf-8") as f:
            f.write(out)
        print(f"Salvo em {nome}")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())

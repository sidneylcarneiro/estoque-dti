"""Consulta do nome de um produto por código de barras (EAN) em múltiplas APIs gratuitas.

A consulta é um complemento da tela de cadastro: nenhuma falha da API externa pode
interromper o preenchimento do formulário. Por isso a função devolve None (e não levanta
exceção) em caso de rede indisponível, timeout, erro HTTP ou produto não encontrado —
o usuário simplesmente digita o nome à mão.

O padrão Chain of Responsibility (fallback) tenta, nesta ordem:
1. BrasilAPI
2. UPCItemDB
3. Mercado Livre

Assim que uma API retornar um nome válido, o restante é ignorado (curto-circuito).
"""
from typing import Any, Optional

import httpx

TIMEOUT_SEGUNDOS = 2.0

URL_BRASILAPI = "https://brasilapi.com.br/api/ean/v1/{codigo}"
URL_UPCITEMDB = "https://api.upcitemdb.com/prod/trial/lookup?upc={codigo}"
URL_MERCADOLIVRE = "https://api.mercadolibre.com/sites/MLB/search?q={codigo}"


def _buscar_brasil_api(codigo: str) -> Optional[str]:
    """Tenta encontrar o nome do produto na BrasilAPI."""
    try:
        resposta = httpx.get(URL_BRASILAPI.format(codigo=codigo), timeout=TIMEOUT_SEGUNDOS)
        resposta.raise_for_status()
        dados: Any = resposta.json()
    except (httpx.HTTPError, ValueError):
        # HTTPError cobre RequestError/timeout e HTTPStatusError (404, 500, ...);
        # ValueError cobre corpo de resposta que não é JSON.
        return None

    if not isinstance(dados, dict):
        return None
    valor = dados.get("name")
    if isinstance(valor, str) and valor.strip():
        return valor.strip()
    return None


def _buscar_upcitemdb(codigo: str) -> Optional[str]:
    """Tenta encontrar o nome do produto na UPCitemdb."""
    try:
        resposta = httpx.get(URL_UPCITEMDB.format(codigo=codigo), timeout=TIMEOUT_SEGUNDOS)
        resposta.raise_for_status()
        dados: Any = resposta.json()
    except (httpx.HTTPError, ValueError):
        return None

    if not isinstance(dados, dict):
        return None
    items = dados.get("items")
    if not isinstance(items, list) or not items:
        return None
    primeiro = items[0]
    if not isinstance(primeiro, dict):
        return None
    titulo = primeiro.get("title")
    if isinstance(titulo, str) and titulo.strip():
        return titulo.strip()
    return None


def _buscar_mercadolivre(codigo: str) -> Optional[str]:
    """Tenta encontrar o nome do produto no Mercado Livre (MLB)."""
    try:
        resposta = httpx.get(URL_MERCADOLIVRE.format(codigo=codigo), timeout=TIMEOUT_SEGUNDOS)
        resposta.raise_for_status()
        dados: Any = resposta.json()
    except (httpx.HTTPError, ValueError):
        return None

    if not isinstance(dados, dict):
        return None
    results = dados.get("results")
    if not isinstance(results, list) or not results:
        return None
    primeiro = results[0]
    if not isinstance(primeiro, dict):
        return None
    titulo = primeiro.get("title")
    if isinstance(titulo, str) and titulo.strip():
        return titulo.strip()
    return None


def consultar_nome_por_ean(codigo_barras: str) -> Optional[str]:
    """Devolve o nome do produto para o EAN informado, ou None se não for possível descobri-lo.

    Tenta as APIs gratuitas em ordem (Chain of Responsibility / fallback). Assim que uma
    API retornar um nome válido, o restante é ignorado (curto-circuito).
    """
    codigo = (codigo_barras or "").strip()
    if not codigo:
        return None

    buscadores = (_buscar_brasil_api, _buscar_upcitemdb, _buscar_mercadolivre)
    for buscar in buscadores:
        try:
            nome = buscar(codigo)
        except Exception:
            # Defesa em profundidade: um buscador que levante exceção não interrompe o fluxo.
            continue
        if nome:
            return nome
    return None

"""Testes do serviço de consulta de EAN com fallback (Chain of Responsibility).

A camada de infraestrutura precisa falhar em silêncio: qualquer erro de rede, timeout,
status HTTP de erro ou corpo inesperado devolve None, nunca uma exceção.

O padrão de fallback tenta, nesta ordem:
1. BrasilAPI
2. UPCItemDB
3. Mercado Livre
"""
import httpx
import pytest

from src.infrastructure import ean_service

URL_BRASILAPI = "https://brasilapi.com.br/api/ean/v1/7894900011517"
URL_UPCITEMDB = "https://api.upcitemdb.com/prod/trial/lookup?upc=7894900011517"
URL_MERCADOLIVRE = "https://api.mercadolibre.com/sites/MLB/search?q=7894900011517"


def _resposta(status_code: int, payload=None, corpo: str | None = None) -> httpx.Response:
    requisicao = httpx.Request("GET", URL_BRASILAPI)
    if corpo is not None:
        return httpx.Response(status_code, text=corpo, request=requisicao)
    return httpx.Response(status_code, json=payload, request=requisicao)


def _mockar_get(monkeypatch, rotas: dict[str, httpx.Response]) -> list[str]:
    """Mock de httpx.get que retorna a resposta cadastrada para cada URL."""
    urls: list[str] = []

    def get_falso(url: str, timeout: float) -> httpx.Response:
        urls.append(url)
        assert timeout == ean_service.TIMEOUT_SEGUNDOS
        if url not in rotas:
            raise AssertionError(f"URL não esperada: {url}")
        return rotas[url]

    monkeypatch.setattr(httpx, "get", get_falso)
    return urls


def _mockar_get_unico(monkeypatch, resposta: httpx.Response) -> list[str]:
    """Mock de httpx.get que ignora a URL e retorna sempre a mesma resposta."""
    urls: list[str] = []

    def get_falso(url: str, timeout: float) -> httpx.Response:
        urls.append(url)
        assert timeout == ean_service.TIMEOUT_SEGUNDOS
        return resposta

    monkeypatch.setattr(httpx, "get", get_falso)
    return urls


def _proibir_consulta(monkeypatch) -> None:
    def get_proibido(*args, **kwargs):
        raise AssertionError("nenhuma requisição deveria ser feita")

    monkeypatch.setattr(httpx, "get", get_proibido)


# ---------- BrasilAPI (privada) ----------

def test_buscar_brasil_api_retorna_nome(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"name": "Refrigerante Cola 350ml"}))
    assert ean_service._buscar_brasil_api("7894900011517") == "Refrigerante Cola 350ml"


def test_buscar_brasil_api_retorna_none_quando_404(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(404, {"message": "não encontrado"}))
    assert ean_service._buscar_brasil_api("7894900011517") is None


def test_buscar_brasil_api_retorna_none_quando_erro_rede(monkeypatch):
    def get_com_erro(url: str, timeout: float) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(httpx, "get", get_com_erro)
    assert ean_service._buscar_brasil_api("7894900011517") is None


def test_buscar_brasil_api_retorna_none_quando_timeout(monkeypatch):
    def get_com_timeout(url: str, timeout: float) -> httpx.Response:
        raise httpx.ConnectTimeout("tempo esgotado")

    monkeypatch.setattr(httpx, "get", get_com_timeout)
    assert ean_service._buscar_brasil_api("7894900011517") is None


def test_buscar_brasil_api_retorna_none_quando_corpo_nao_e_json(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, corpo="<html>manutenção</html>"))
    assert ean_service._buscar_brasil_api("7894900011517") is None


def test_buscar_brasil_api_retorna_none_quando_resposta_nao_e_dict(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, [{"name": "Cabo"}]))
    assert ean_service._buscar_brasil_api("7894900011517") is None


def test_buscar_brasil_api_retorna_none_quando_sem_name_valido(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"ean": "7894900011517", "name": "   "}))
    assert ean_service._buscar_brasil_api("7894900011517") is None


# ---------- Mercado Livre (privada) ----------

def test_buscar_mercadolivre_retorna_titulo(monkeypatch):
    _mockar_get_unico(
        monkeypatch, _resposta(200, {"results": [{"title": "Produto ML"}]})
    )
    assert ean_service._buscar_mercadolivre("7894900011517") == "Produto ML"


def test_buscar_mercadolivre_retorna_none_quando_results_vazio(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"results": []}))
    assert ean_service._buscar_mercadolivre("7894900011517") is None


def test_buscar_mercadolivre_retorna_none_quando_results_nao_e_lista(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"results": "não é lista"}))
    assert ean_service._buscar_mercadolivre("7894900011517") is None


def test_buscar_mercadolivre_retorna_none_quando_primeiro_nao_e_dict(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"results": ["não é dict"]}))
    assert ean_service._buscar_mercadolivre("7894900011517") is None


def test_buscar_mercadolivre_retorna_none_quando_sem_titulo_valido(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"results": [{"title": "   "}]}))
    assert ean_service._buscar_mercadolivre("7894900011517") is None


def test_buscar_mercadolivre_retorna_none_quando_resposta_nao_e_dict(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, ["não é dict"]))
    assert ean_service._buscar_mercadolivre("7894900011517") is None


def test_buscar_mercadolivre_retorna_none_quando_erro_rede(monkeypatch):
    def get_com_erro(url: str, timeout: float) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(httpx, "get", get_com_erro)
    assert ean_service._buscar_mercadolivre("7894900011517") is None


# ---------- UPCitemdb (privada) ----------

def test_buscar_upcitemdb_retorna_titulo(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"items": [{"title": "Produto Y"}]}))
    assert ean_service._buscar_upcitemdb("7894900011517") == "Produto Y"


def test_buscar_upcitemdb_retorna_none_quando_items_vazio(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"items": []}))
    assert ean_service._buscar_upcitemdb("7894900011517") is None


def test_buscar_upcitemdb_retorna_none_quando_items_nao_e_lista(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"items": "não é lista"}))
    assert ean_service._buscar_upcitemdb("7894900011517") is None


def test_buscar_upcitemdb_retorna_none_quando_primeiro_nao_e_dict(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"items": ["não é dict"]}))
    assert ean_service._buscar_upcitemdb("7894900011517") is None


def test_buscar_upcitemdb_retorna_none_quando_sem_titulo_valido(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"items": [{"title": "   "}]}))
    assert ean_service._buscar_upcitemdb("7894900011517") is None


def test_buscar_upcitemdb_retorna_none_quando_resposta_nao_e_dict(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, ["não é dict"]))
    assert ean_service._buscar_upcitemdb("7894900011517") is None


def test_buscar_upcitemdb_retorna_none_quando_erro_rede(monkeypatch):
    def get_com_erro(url: str, timeout: float) -> httpx.Response:
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(httpx, "get", get_com_erro)
    assert ean_service._buscar_upcitemdb("7894900011517") is None


# ---------- consultar_nome_por_ean (pública, fallback) ----------

def test_codigo_vazio_nao_consulta_a_api(monkeypatch):
    _proibir_consulta(monkeypatch)
    for codigo in ("", "   ", None):
        assert ean_service.consultar_nome_por_ean(codigo) is None


def test_encontra_na_primeira_api_e_nao_chama_as_outras(monkeypatch):
    rotas = {
        URL_BRASILAPI: _resposta(200, {"name": "Refrigerante Cola 350ml"}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("7894900011517") == "Refrigerante Cola 350ml"
    assert urls == [URL_BRASILAPI]


def test_falha_na_primeira_e_encontra_na_segunda(monkeypatch):
    rotas = {
        URL_BRASILAPI: _resposta(404, {"message": "não encontrado"}),
        URL_UPCITEMDB: _resposta(200, {"items": [{"title": "Produto UPC"}]}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("7894900011517") == "Produto UPC"
    assert urls == [URL_BRASILAPI, URL_UPCITEMDB]


def test_falha_na_primeira_e_segunda_e_encontra_na_terceira(monkeypatch):
    rotas = {
        URL_BRASILAPI: _resposta(500, {"message": "erro"}),
        URL_UPCITEMDB: _resposta(200, {"items": []}),
        URL_MERCADOLIVRE: _resposta(200, {"results": [{"title": "Produto ML"}]}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("7894900011517") == "Produto ML"
    assert urls == [URL_BRASILAPI, URL_UPCITEMDB, URL_MERCADOLIVRE]


def test_brasilapi_e_upcitemdb_falham_mercadolivre_retorna_sucesso(monkeypatch):
    """Cenário solicitado: BrasilAPI e UPCItemDB falham/retornam vazio,
    mas o Mercado Livre retorna sucesso com o nome extraído de results."""
    rotas = {
        URL_BRASILAPI: _resposta(404, {"message": "não encontrado"}),
        URL_UPCITEMDB: _resposta(200, {"items": []}),
        URL_MERCADOLIVRE: _resposta(200, {"results": [{"title": "Notebook Dell Inspiron"}]}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("7894900011517") == "Notebook Dell Inspiron"
    assert urls == [URL_BRASILAPI, URL_UPCITEMDB, URL_MERCADOLIVRE]


def test_todas_as_apis_falham_devolve_none(monkeypatch):
    rotas = {
        URL_BRASILAPI: _resposta(404, {"message": "não encontrado"}),
        URL_UPCITEMDB: _resposta(200, {"items": []}),
        URL_MERCADOLIVRE: _resposta(200, {"results": []}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("7894900011517") is None
    assert urls == [URL_BRASILAPI, URL_UPCITEMDB, URL_MERCADOLIVRE]


def test_excecao_inesperada_de_um_buscador_nao_interrompe_o_fallback(monkeypatch):
    def buscar_que_quebra(codigo: str) -> str | None:
        raise RuntimeError("inexperado")

    monkeypatch.setattr(ean_service, "_buscar_brasil_api", buscar_que_quebra)

    rotas = {
        URL_UPCITEMDB: _resposta(200, {"items": [{"title": "Produto UPC"}]}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("7894900011517") == "Produto UPC"
    assert urls == [URL_UPCITEMDB]


def test_apara_o_codigo_antes_de_consultar(monkeypatch):
    rotas = {
        URL_BRASILAPI: _resposta(200, {"name": "Cabo CAT6"}),
    }
    urls = _mockar_get(monkeypatch, rotas)
    assert ean_service.consultar_nome_por_ean("  7894900011517  ") == "Cabo CAT6"
    assert urls == [URL_BRASILAPI]


def test_apara_o_nome_recebido(monkeypatch):
    _mockar_get_unico(monkeypatch, _resposta(200, {"name": "  Caneta esferográfica  "}))
    assert ean_service.consultar_nome_por_ean("7894900011517") == "Caneta esferográfica"

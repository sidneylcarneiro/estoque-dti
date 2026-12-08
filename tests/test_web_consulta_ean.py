"""Testes da rota HTMX que busca o nome do produto pelo código de barras (EAN).

A rota nunca devolve erro para a tela: com nome encontrado devolve o input preenchido,
e com qualquer falha da API externa devolve o input vazio para digitação manual.
"""
import httpx

URL_EAN = "https://brasilapi.com.br/api/ean/v1"
ROTA = "/insumos/consulta-ean/7894900011517"
CAMPO_VAZIO = '<input type="text" name="nome" id="nome" class="form-control" maxlength="255" required>'


def _resposta(status_code: int, payload=None) -> httpx.Response:
    return httpx.Response(status_code, json=payload, request=httpx.Request("GET", ROTA))


def _mockar_ean(monkeypatch, resposta=None, erro: Exception | None = None) -> list[str]:
    urls: list[str] = []

    def get_falso(url: str, timeout: float) -> httpx.Response:
        urls.append(url)
        if erro is not None:
            raise erro
        return resposta

    monkeypatch.setattr(httpx, "get", get_falso)
    return urls


def test_consulta_ean_exige_login(cliente):
    assert cliente.get(ROTA).status_code == 401


def test_consulta_ean_preenche_o_campo_nome(cliente, logar, monkeypatch):
    logar("joao")
    urls = _mockar_ean(monkeypatch, _resposta(200, {"ean": "7894900011517", "name": "Refrigerante Cola 350ml"}))

    resposta = cliente.get(ROTA)

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert resposta.text == (
        '<input type="text" name="nome" id="nome" class="form-control" maxlength="255"'
        ' value="Refrigerante Cola 350ml" required>'
    )
    assert urls == [f"{URL_EAN}/7894900011517"]


def test_consulta_ean_nao_encontrado_devolve_campo_vazio(cliente, logar, monkeypatch):
    logar("joao")
    _mockar_ean(monkeypatch, _resposta(404, {"message": "EAN não encontrado"}))

    resposta = cliente.get(ROTA)

    assert resposta.status_code == 200
    assert resposta.text == CAMPO_VAZIO


def test_consulta_ean_com_erro_do_servidor_devolve_campo_vazio(cliente, logar, monkeypatch):
    logar("joao")
    _mockar_ean(monkeypatch, _resposta(500, {"message": "Erro interno"}))

    resposta = cliente.get(ROTA)

    assert resposta.status_code == 200
    assert resposta.text == CAMPO_VAZIO


def test_consulta_ean_com_timeout_devolve_campo_vazio(cliente, logar, monkeypatch):
    logar("joao")
    _mockar_ean(monkeypatch, erro=httpx.ConnectTimeout("tempo esgotado"))

    resposta = cliente.get(ROTA)

    assert resposta.status_code == 200
    assert resposta.text == CAMPO_VAZIO


def test_consulta_ean_com_falha_de_rede_devolve_campo_vazio(cliente, logar, monkeypatch):
    logar("joao")
    _mockar_ean(monkeypatch, erro=httpx.ConnectError("sem rede"))

    resposta = cliente.get(ROTA)

    assert resposta.status_code == 200
    assert resposta.text == CAMPO_VAZIO


def test_consulta_ean_escapa_o_nome_recebido(cliente, logar, monkeypatch):
    logar("joao")
    _mockar_ean(monkeypatch, _resposta(200, {"name": 'Cabo "X" <b>&'}))

    resposta = cliente.get(ROTA)

    assert resposta.status_code == 200
    assert 'value="Cabo &quot;X&quot; &lt;b&gt;&amp;"' in resposta.text
    assert "<b>" not in resposta.text

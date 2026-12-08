"""Testes HTTP da rota de consulta local UI: GET /insumos/{codigo_barras}/resumo/ui e busca universal."""

ROTA_RESUMO = "/insumos/PARAF-M6/resumo/ui"
ROTA_NAO_ENCONTRADO = "/insumos/NAO-EXISTE/resumo/ui"
ROTA_BUSCA_LOCAL = "/insumos/busca-local/ui"


def _cadastrar(cliente, codigo_barras: str = "PARAF-M6", nome: str = "Parafuso M6", saldo: int = 0):
    cliente.post(
        "/insumos",
        json={"codigo_barras": codigo_barras, "nome": nome, "categoria": "Fixadores", "estoque_minimo": 5},
    )
    if saldo > 0:
        cliente.post("/insumos/entrada", json={"codigo_barras": codigo_barras, "quantidade": saldo})


# ---------- GET /insumos/{codigo_barras}/resumo/ui ----------


def test_resumo_ui_exige_login(cliente):
    assert cliente.get(ROTA_RESUMO).status_code == 401


def test_resumo_ui_insumo_encontrado_retorna_html_com_nome_e_saldo(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente, saldo=10)

    resposta = cliente.get(ROTA_RESUMO)

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert "Parafuso M6" in resposta.text
    assert "Saldo: 10" in resposta.text
    assert 'class="text-success fw-bold"' in resposta.text


def test_resumo_ui_insumo_nao_encontrado_retorna_404_alerta(cliente, logar):
    logar("joao")

    resposta = cliente.get(ROTA_NAO_ENCONTRADO)

    assert resposta.status_code == 404
    assert resposta.headers["content-type"].startswith("text/html")
    assert "Código não cadastrado" in resposta.text
    assert 'class="text-danger fw-bold"' in resposta.text


def test_resumo_ui_escape_nome_insumo(cliente, logar, insumos):
    logar("joao")
    cliente.post(
        "/insumos",
        json={"codigo_barras": "XSS-01", "nome": '<script>alert("xss")</script>', "categoria": "Cat", "estoque_minimo": 1},
    )

    resposta = cliente.get("/insumos/XSS-01/resumo/ui")

    assert resposta.status_code == 200
    assert '&lt;script&gt;' in resposta.text
    assert '<script>' not in resposta.text


# ---------- GET /insumos/busca-local/ui (busca universal) ----------


def test_busca_local_exige_login(cliente):
    assert cliente.get(ROTA_BUSCA_LOCAL + "?termo=PARA").status_code == 401


def test_busca_local_nenhum_item_retorna_dropdown(cliente, logar):
    logar("joao")

    resposta = cliente.get(ROTA_BUSCA_LOCAL, params={"termo": "XYZ-NAO-EXISTE"})

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert 'class="dropdown-menu show w-100"' in resposta.text
    assert "Nenhum item encontrado." in resposta.text
    assert 'class="dropdown-item text-danger"' in resposta.text


def test_busca_local_item_unico_codigo_exato_retorna_script_selecionar(cliente, logar, insumos):
    """Regra de Ouro: leitor USB bipeia código exato → retorna script que chama selecionarInsumo diretamente."""
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6", saldo=10)

    resposta = cliente.get(ROTA_BUSCA_LOCAL, params={"termo": "PARAF-M6"})

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert "selecionarInsumo" in resposta.text
    assert "PARAF-M6" in resposta.text
    assert "Parafuso M6" in resposta.text
    assert "10" in resposta.text


def test_busca_local_busca_por_nome_retorna_dropdown(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6", saldo=10)

    resposta = cliente.get(ROTA_BUSCA_LOCAL, params={"termo": "parafuso"})

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert 'class="dropdown-menu show w-100"' in resposta.text
    assert "Parafuso M6" in resposta.text
    assert "selecionarInsumo" in resposta.text


def test_busca_local_multiplos_itens_retorna_dropdown(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6", saldo=10)
    _cadastrar(cliente, codigo_barras="PARAF-M8", nome="Parafuso M8", saldo=5)

    resposta = cliente.get(ROTA_BUSCA_LOCAL, params={"termo": "PARAF"})

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/html")
    assert 'class="dropdown-menu show w-100"' in resposta.text
    assert "Parafuso M6" in resposta.text
    assert "Parafuso M8" in resposta.text
    assert "selecionarInsumo('PARAF-M6'" in resposta.text
    assert "selecionarInsumo('PARAF-M8'" in resposta.text


def test_busca_local_termo_vazio_retorna_dropdown_ordenado(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6", saldo=10)
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede", saldo=3)

    resposta = cliente.get(ROTA_BUSCA_LOCAL, params={"termo": ""})

    assert resposta.status_code == 200
    assert 'class="dropdown-menu show w-100"' in resposta.text
    assert "Parafuso M6" in resposta.text
    assert "Cabo de Rede" in resposta.text
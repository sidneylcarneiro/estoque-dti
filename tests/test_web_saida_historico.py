"""Testes HTTP das telas Dar Saída (GET /saida, POST /saida) e Histórico global (GET /historico)."""


def _cadastrar(cliente, codigo_barras: str = "PARAF-M6", nome: str = "Parafuso M6"):
    return cliente.post(
        "/insumos",
        json={"codigo_barras": codigo_barras, "nome": nome, "categoria": "Fixadores", "estoque_minimo": 5},
    )


# ---------- GET /saida ----------


def test_pagina_saida_exige_login(cliente):
    assert cliente.get("/saida").status_code == 401


def test_pagina_saida_tem_input_de_busca_universal_quantidade_e_observacoes(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    texto = cliente.get("/saida").text

    assert 'id="termo_busca_saida"' in texto
    assert 'name="termo_busca"' in texto
    assert 'id="resumo-item-local"' in texto
    assert 'hx-get="/insumos/busca-local/ui"' in texto
    assert 'hx-trigger="keyup changed delay:500ms, keyup[key==\'Enter\']"' in texto
    assert 'hx-target="#dropdown-busca-local"' in texto
    assert 'id="dropdown-busca-local"' in texto
    assert 'data-leitor-codigo-barras' in texto
    assert 'data-proximo-campo="saida-quantidade"' in texto
    # Input hidden para o código exato (preenchido pelo HTMX)
    assert '<input type="hidden" name="codigo_barras" id="codigo_barras_hidden_saida">' in texto
    # Não deve mais conter select
    assert 'select-codigo-barras-saida' not in texto
    assert '<select' not in texto
    assert 'name="quantidade"' in texto
    assert 'name="observacoes"' in texto


# ---------- POST /saida ----------


def test_saida_ui_sem_login_retorna_401(cliente):
    assert cliente.post("/saida", data={"codigo_barras": "X", "quantidade": 1}).status_code == 401


def test_saida_ui_registra_saida_e_mostra_sucesso(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/insumos/entrada", json={"codigo_barras": "PARAF-M6", "quantidade": 5})

    resposta = cliente.post("/saida", data={"codigo_barras": "PARAF-M6", "quantidade": 2, "observacoes": "Chamado 42"})

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 3


def test_saida_ui_sem_saldo_retorna_422_com_mensagem_de_saldo_insuficiente(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/saida", data={"codigo_barras": "PARAF-M6", "quantidade": 5})

    assert resposta.status_code == 422
    assert resposta.headers["HX-Retarget"] == "#alerta-saida"
    assert "Saldo insuficiente" in resposta.text
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 0


def test_saida_ui_de_codigo_barras_inexistente_retorna_422(cliente, logar):
    logar("joao")

    resposta = cliente.post("/saida", data={"codigo_barras": "NAO-EXISTE", "quantidade": 1})

    assert resposta.status_code == 422
    assert "NAO-EXISTE" in resposta.text


def test_saida_ui_com_quantidade_zero_retorna_422(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/saida", data={"codigo_barras": "PARAF-M6", "quantidade": 0})

    assert resposta.status_code == 422
    assert "maior que zero" in resposta.text


# ---------- GET /historico ----------


def test_historico_global_exige_login(cliente):
    assert cliente.get("/historico").status_code == 401


def test_historico_global_lista_movimentacoes_de_todos_os_insumos(cliente, logar):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6")
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede")
    cliente.post("/insumos/entrada", json={"codigo_barras": "PARAF-M6", "quantidade": 10})
    cliente.post(
        "/entrada",
        data={"tipo_entrada": "existente", "codigo_barras": "CABO-CAT6", "quantidade": 3, "observacoes": "Chamado 42"},
    )

    texto = cliente.get("/historico").text

    assert "<html" in texto
    assert 'id="tabela-historico-geral"' in texto
    assert "PARAF-M6" in texto
    assert "CABO-CAT6" in texto
    assert "Chamado 42" in texto
    assert "João Silva" in texto
    assert texto.index("Chamado 42") < texto.index("PARAF-M6")


def test_historico_global_vazio_mostra_mensagem(cliente, logar):
    logar("joao")

    texto = cliente.get("/historico").text

    assert "Nenhuma movimentação registrada." in texto


# ---------- HX-Trigger (SweetAlert2) ----------


def test_saida_ui_sucesso_envia_hx_trigger_mostrar_alerta_com_limpeza_do_form(cliente, logar):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/insumos/entrada", json={"codigo_barras": "PARAF-M6", "quantidade": 5})

    resposta = cliente.post("/saida", data={"codigo_barras": "PARAF-M6", "quantidade": 2})

    trigger = resposta.headers["HX-Trigger"]
    assert "mostrarAlerta" in trigger
    assert "success" in trigger
    assert "form-saida" in trigger


def test_saida_ui_erro_envia_hx_trigger_mostrar_alerta_erro(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/saida", data={"codigo_barras": "PARAF-M6", "quantidade": 5})

    assert resposta.status_code == 422
    assert "mostrarAlerta" in resposta.headers["HX-Trigger"]
    assert "error" in resposta.headers["HX-Trigger"]


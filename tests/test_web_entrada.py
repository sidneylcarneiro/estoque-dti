"""Testes HTTP da tela de Entrada: GET /entrada (item existente ou novo) e POST /entrada."""
import re

from src.domain.insumo import Insumo


def _cadastrar(cliente, codigo_barras: str = "PARAF-M6", nome: str = "Parafuso M6", estoque_minimo: int = 5):
    return cliente.post(
        "/insumos",
        json={"codigo_barras": codigo_barras, "nome": nome, "categoria": "Fixadores", "estoque_minimo": estoque_minimo},
    )


def _dados_novo_item(**extra) -> dict:
    dados = {
        "tipo_entrada": "novo",
        "codigo_barras": "CABO-CAT6",
        "nome": "Cabo CAT6",
        "categoria": "Cabos",
        "estoque_minimo": 3,
        "quantidade": 7,
        "observacoes": "Compra NF 9",
    }
    dados.update(extra)
    return dados


# ---------- GET /entrada ----------


def test_pagina_entrada_exige_login(cliente):
    assert cliente.get("/entrada").status_code == 401


def test_pagina_entrada_tem_input_de_busca_universal(cliente, logar):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6")
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede")

    texto = cliente.get("/entrada").text

    assert 'id="termo_busca_entrada"' in texto
    assert 'name="termo_busca"' in texto
    assert 'id="resumo-item-local"' in texto
    assert 'hx-get="/insumos/busca-local/ui"' in texto
    assert 'hx-trigger="keyup changed delay:500ms, keyup[key==\'Enter\']"' in texto
    assert 'hx-target="#dropdown-busca-local"' in texto
    assert 'id="dropdown-busca-local"' in texto
    assert 'data-leitor-codigo-barras' in texto
    assert 'data-proximo-campo="entrada-quantidade"' in texto
    # Input hidden para o código exato (preenchido pelo HTMX)
    assert '<input type="hidden" name="codigo_barras" id="codigo_barras_hidden_entrada">' in texto
    # O input visível NÃO deve ter name="codigo_barras"
    assert 'name="termo_busca"' in texto
    # Não deve mais conter o antigo select de código de barras (o campo usa busca HTMX)
    assert 'select-codigo-barras-existente' not in texto


def test_pagina_entrada_oferece_reposicao_ou_novo_item_por_radio(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert 'name="tipo_entrada" id="tipo-existente" value="existente"' in texto
    assert 'name="tipo_entrada" id="tipo-novo" value="novo"' in texto
    assert "Item Existente (Reposição)" in texto
    assert "Novo Item" in texto


def test_pagina_entrada_tem_campos_de_quantidade_observacoes_e_cadastro(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert 'name="quantidade"' in texto
    assert 'name="observacoes"' in texto
    assert 'name="nome"' in texto
    assert 'name="categoria"' in texto
    assert 'name="estoque_minimo"' in texto


CATEGORIAS_PADRONIZADAS = [
    "Ativos",
    "Limpeza",
    "Periféricos",
    "Cabos",
    "Conectores",
    "Adaptadores",
    "Ferramentas",
]


def test_pagina_entrada_select_de_categorias_padronizadas(cliente, logar):
    """O <select> de categorias deve conter exatamente as categorias da Linguagem Ubíqua."""
    logar("joao")

    texto = cliente.get("/entrada").text

    inicio = texto.index("<select")
    fim = texto.index("</select>", inicio)
    trecho = texto[inicio:fim]
    assert 'id="novo-categoria"' in trecho
    assert 'name="categoria"' in trecho
    assert "disabled" in trecho
    opcoes = re.findall(r'<option value="([^"]+)">', trecho)
    assert opcoes == CATEGORIAS_PADRONIZADAS


def test_entrada_de_novo_item_com_categoria_nao_padronizada_retorna_422(cliente, logar, insumos):
    logar("joao")

    resposta = cliente.post("/entrada", data=_dados_novo_item(categoria="Fixadores"))

    assert resposta.status_code == 422
    assert "padronizada" in resposta.text
    assert insumos.listar_todos() == []


def test_entrada_de_novo_item_com_categoria_padronizada_ativos(cliente, logar, insumos):
    """Linguagem Ubíqua: 'Ativos' controla equipamentos de TI com patrimônio no estoque normal."""
    logar("joao")

    resposta = cliente.post(
        "/entrada",
        data=_dados_novo_item(
            codigo_barras="NOTEBOOK-DELL",
            nome="Notebook Dell",
            categoria="Ativos",
            estoque_minimo=2,
            quantidade=3,
        ),
    )

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    insumo = insumos.buscar_por_codigo_barras("NOTEBOOK-DELL")
    assert insumo.categoria == "Ativos"
    assert insumo.saldo == 3


def test_form_de_entrada_usa_multipart_e_desabilita_validacao_nativa(cliente, logar):
    """A validação nativa do navegador trava quando há campos ocultos por aba;
    o novalidate delega isso ao backend (422 → alerta HTMX). O multipart é
    essencial para o envio do arquivo de imagem.
    """
    logar("joao")
    texto = cliente.get("/entrada").text

    form = texto[texto.index('<form class="card-body"'):]
    assert "id=\"form-entrada\"" in form
    assert 'enctype="multipart/form-data"' in texto
    assert 'hx-encoding="multipart/form-data"' in texto
    # novalidate: desliga a validação nativa que silencia o submit com abas ocultas.
    assert "novalidate" in texto


# ---------- POST /entrada: item existente ----------


def test_entrada_exige_login(cliente):
    resposta = cliente.post("/entrada", data={"tipo_entrada": "existente", "codigo_barras": "X", "quantidade": 1})

    assert resposta.status_code == 401


def test_entrada_de_item_existente_registra_e_mostra_sucesso(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post(
        "/entrada",
        data={"tipo_entrada": "existente", "codigo_barras": "PARAF-M6", "quantidade": 10, "observacoes": "Compra NF 1"},
    )

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 10
    assert insumos.listar_movimentacoes_por_codigo_barras("PARAF-M6")[0].observacoes == "Compra NF 1"


def test_entrada_de_item_existente_codigo_barras_inexistente_retorna_422(cliente, logar):
    logar("joao")

    resposta = cliente.post("/entrada", data={"tipo_entrada": "existente", "codigo_barras": "NAO-EXISTE", "quantidade": 1})

    assert resposta.status_code == 422
    assert "NAO-EXISTE" in resposta.text


def test_entrada_de_item_existente_sem_codigo_barras_retorna_422(cliente, logar):
    logar("joao")

    resposta = cliente.post("/entrada", data={"tipo_entrada": "existente", "codigo_barras": "", "quantidade": 1})

    assert resposta.status_code == 422
    assert "Selecione um item na busca" in resposta.text


def test_entrada_de_item_existente_sem_codigo_barras_apenas_espacos_retorna_422(cliente, logar):
    logar("joao")

    resposta = cliente.post("/entrada", data={"tipo_entrada": "existente", "codigo_barras": "   ", "quantidade": 1})

    assert resposta.status_code == 422
    assert "Selecione um item na busca" in resposta.text


def test_entrada_de_item_existente_com_quantidade_zero_retorna_422(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/entrada", data={"tipo_entrada": "existente", "codigo_barras": "PARAF-M6", "quantidade": 0})

    assert resposta.status_code == 422
    assert "maior que zero" in resposta.text
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 0


# ---------- POST /entrada: novo item ----------


def test_entrada_de_novo_item_cadastra_insumo_e_registra_entrada(cliente, logar, insumos, usuarios):
    logar("joao")

    resposta = cliente.post("/entrada", data=_dados_novo_item())

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    insumo = insumos.buscar_por_codigo_barras("CABO-CAT6")
    assert insumo.nome == "Cabo CAT6"
    assert insumo.estoque_minimo == 3
    assert insumo.saldo == 7
    assert insumo.cadastrado_por_id == usuarios.buscar_por_username("joao").id
    assert insumos.listar_movimentacoes_por_codigo_barras("CABO-CAT6")[0].observacoes == "Compra NF 9"


def test_entrada_de_novo_item_com_codigo_barras_existente_retorna_422_sem_alterar_saldo(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/entrada", data=_dados_novo_item(codigo_barras="PARAF-M6", nome="Outro"))

    assert resposta.status_code == 422
    # Jinja2 escapa as aspas simples da mensagem como &#39;, então conferimos as partes do texto.
    assert "Já existe um insumo com código de barras" in resposta.text
    assert "PARAF-M6" in resposta.text
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 0


def test_entrada_de_novo_item_com_quantidade_invalida_nao_cadastra_nada(cliente, logar, insumos):
    logar("joao")

    resposta = cliente.post("/entrada", data=_dados_novo_item(quantidade=0))

    assert resposta.status_code == 422
    assert "maior que zero" in resposta.text
    assert insumos.buscar_por_codigo_barras("CABO-CAT6") is None


def test_entrada_de_novo_item_sem_campos_obrigatorios_retorna_422(cliente, logar, insumos):
    logar("joao")

    resposta = cliente.post("/entrada", data=_dados_novo_item(codigo_barras="", nome="", categoria=""))

    assert resposta.status_code == 422
    assert "obrigatórios" in resposta.text
    assert insumos.listar_todos() == []


def test_entrada_de_novo_item_com_estoque_minimo_negativo_retorna_422(cliente, logar, insumos):
    logar("joao")

    resposta = cliente.post("/entrada", data=_dados_novo_item(estoque_minimo=-1))

    assert resposta.status_code == 422
    assert "negativo" in resposta.text
    assert insumos.listar_todos() == []


# ---------- POST /entrada: upload de imagem ----------


def _dados_novo_item_com_arquivo(**extra) -> tuple:
    dados = {
        "tipo_entrada": "novo",
        "codigo_barras": "CABO-CAT6",
        "nome": "Cabo CAT6",
        "categoria": "Cabos",
        "estoque_minimo": 3,
        "quantidade": 7,
        "observacoes": "Compra NF 9",
    }
    dados.update(extra)
    arquivo = ("cabo.jpg", b"fake-image-bytes", "image/jpeg")
    return dados, arquivo


def test_entrada_de_novo_item_com_imagem_salva_url(cliente, logar, insumos, tmp_path):
    logar("joao")

    dados, arquivo = _dados_novo_item_com_arquivo()
    resposta = cliente.post("/entrada", data=dados, files={"imagem": arquivo})

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    insumo = insumos.buscar_por_codigo_barras("CABO-CAT6")
    assert insumo.imagem_url == "/uploads/CABO-CAT6.jpg"


def test_entrada_de_reposicao_com_imagem_atualiza_foto(cliente, logar, insumos, tmp_path):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post(
        "/entrada",
        data={
            "tipo_entrada": "existente",
            "codigo_barras": "PARAF-M6",
            "quantidade": 10,
            "observacoes": "Compra NF 1",
        },
        files={"imagem": ("parafuso.png", b"fake-png-bytes", "image/png")},
    )

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    insumo = insumos.buscar_por_codigo_barras("PARAF-M6")
    assert insumo.imagem_url == "/uploads/PARAF-M6.png"


def test_entrada_de_reposicao_sem_imagem_nao_altera_foto(cliente, logar, insumos):
    logar("joao")
    insumos.salvar(
        Insumo(
            codigo_barras="PARAF-M6",
            nome="Parafuso M6",
            categoria="Fixadores",
            estoque_minimo=5,
            imagem_url="/uploads/PARAF-M6-antigo.jpg",
        )
    )

    resposta = cliente.post(
        "/entrada",
        data={
            "tipo_entrada": "existente",
            "codigo_barras": "PARAF-M6",
            "quantidade": 10,
            "observacoes": "Compra NF 1",
        },
    )

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    # Foto antiga deve ser preservada quando nenhum arquivo é enviado.
    assert insumos.buscar_por_codigo_barras("PARAF-M6").imagem_url == "/uploads/PARAF-M6-antigo.jpg"


def test_entrada_faltando_campo_obrigatorio_retorna_html_422(cliente, logar, insumos):
    """RequestValidationError (ex.: quantidade ausente) deve virar HTML 422 para o
    HTMX exibir no #alerta-entrada, nunca um JSON que o HTMX ignora.
    """
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post(
        "/entrada",
        data={"tipo_entrada": "existente", "codigo_barras": "PARAF-M6"},
    )

    assert resposta.status_code == 422
    assert "<html" not in resposta.text
    assert "Erro de validação" in resposta.text
    assert 'role="alert"' in resposta.text


# ---------- HX-Trigger (SweetAlert2) ----------


def test_entrada_sucesso_envia_hx_trigger_mostrar_alerta_com_limpeza_do_form(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post(
        "/entrada",
        data={"tipo_entrada": "existente", "codigo_barras": "PARAF-M6", "quantidade": 10},
    )

    trigger = resposta.headers["HX-Trigger"]
    assert "mostrarAlerta" in trigger
    assert "success" in trigger
    assert "form-entrada" in trigger


def test_entrada_erro_envia_hx_trigger_mostrar_alerta_erro(cliente, logar):
    logar("joao")

    resposta = cliente.post(
        "/entrada",
        data={"tipo_entrada": "existente", "codigo_barras": "NAO-EXISTE", "quantidade": 1},
    )

    assert resposta.status_code == 422
    assert "mostrarAlerta" in resposta.headers["HX-Trigger"]
    assert "error" in resposta.headers["HX-Trigger"]


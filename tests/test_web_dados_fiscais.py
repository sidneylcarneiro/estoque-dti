"""Testes HTTP dos dados fiscais de compra, do histórico global e da navegação do fluxo de estoque."""
from datetime import date


def _cadastrar(cliente, codigo_barras: str = "PARAF-M6", nome: str = "Parafuso M6"):
    return cliente.post(
        "/insumos",
        json={"codigo_barras": codigo_barras, "nome": nome, "categoria": "Fixadores", "estoque_minimo": 5},
    )


def _dados_entrada(**extra) -> dict:
    dados = {
        "tipo_entrada": "existente",
        "codigo_barras": "PARAF-M6",
        "quantidade": 4,
        "observacoes": "Reposição",
        "dados_nota": "NF 555",
        "data_recebimento": "2026-09-10",
    }
    dados.update(extra)
    return dados


# ---------- GET /entrada: campos fiscais ----------


def test_pagina_entrada_tem_nota_fiscal_data_de_recebimento_e_observacoes(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert 'name="dados_nota"' in texto
    assert 'name="data_recebimento"' in texto
    assert 'type="date"' in texto
    assert 'name="observacoes"' in texto


def test_pagina_entrada_preenche_data_de_recebimento_com_hoje(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert f'value="{date.today().isoformat()}"' in texto


# ---------- POST /entrada: dados fiscais ----------


def test_entrada_grava_nota_fiscal_e_data_de_recebimento(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/entrada", data=_dados_entrada())

    assert resposta.status_code == 200
    assert "alert-success" in resposta.text
    [movimentacao] = insumos.listar_movimentacoes_por_codigo_barras("PARAF-M6")
    assert movimentacao.dados_nota == "NF 555"
    assert movimentacao.data_recebimento == date(2026, 9, 10)
    assert movimentacao.observacoes == "Reposição"


def test_entrada_sem_data_de_recebimento_grava_none(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/entrada", data=_dados_entrada(data_recebimento=""))

    assert resposta.status_code == 200
    [movimentacao] = insumos.listar_movimentacoes_por_codigo_barras("PARAF-M6")
    assert movimentacao.data_recebimento is None


def test_entrada_com_data_de_recebimento_invalida_retorna_422_sem_movimentar(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/entrada", data=_dados_entrada(data_recebimento="nao-e-data"))

    assert resposta.status_code == 422
    assert "Data de recebimento inválida" in resposta.text
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 0


# ---------- GET /historico ----------


def test_historico_global_mostra_colunas_do_fluxo_com_nome_do_item_e_nota_fiscal(cliente, logar):
    logar("joao")
    _cadastrar(cliente, nome="Parafuso M6")
    cliente.post("/entrada", data=_dados_entrada())

    texto = cliente.get("/historico").text

    for cabecalho in ["Data/Hora", "Tipo", "Quantidade", "Usuário", "Nome do Item", "Observações", "Nota Fiscal"]:
        assert f">{cabecalho}</th>" in texto
    assert "Parafuso M6" in texto
    assert "NF 555" in texto


# ---------- Navegação e listagem ----------


def test_navbar_mostra_os_quatro_destinos_do_fluxo(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    for destino in ["📦 Estoque", "📥 Dar Entrada", "📤 Dar Saída", "🕒 Histórico Global"]:
        assert destino in texto


def test_listagem_principal_e_somente_consulta_sem_botoes_de_acao(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    texto = cliente.get("/").text

    assert "Parafuso M6" in texto
    assert "bi-plus-lg" not in texto
    assert "bi-dash-lg" not in texto
    assert "bi-clock-history" not in texto


# ---------- GET /entrada: leitor de código de barras no campo Nota Fiscal ----------

CHAVE_NFE_44 = "11111111111122222222222233333333333344444444"
CHAVE_NFE_44_MASCARADA = "111111111111...4444"
CHAVE_NFE_43 = "1111111111112222222222223333333333334444444"


def test_pagina_entrada_tem_leitor_de_codigo_barras_no_campo_nota_fiscal(cliente, logar):
    """O campo Nota Fiscal aceita bipar a chave de 44 dígitos sem enviar o formulário prematuramente."""
    logar("joao")

    texto = cliente.get("/entrada").text

    assert 'id="entrada-dados-nota" name="dados_nota" maxlength="44"' in texto
    assert 'data-leitor-codigo-barras' in texto
    assert 'data-proximo-campo="entrada-observacoes"' in texto
    assert 'placeholder="Bipe a chave de 44 dígitos da NFe"' in texto


# ---------- GET /historico: nota fiscal inteligente ----------

def test_historico_global_renderiza_chave_de_acesso_mascarada_com_link_sefaz_e_botao_copiar(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/entrada", data=_dados_entrada(dados_nota=CHAVE_NFE_44))

    texto = cliente.get("/historico").text

    assert CHAVE_NFE_44_MASCARADA in texto
    assert "https://www.nfe.fazenda.gov.br/portal/consultaRecaptcha.aspx" in texto
    assert 'target="_blank"' in texto
    assert f"copiarChaveNFe('{CHAVE_NFE_44}')" in texto
    assert "navigator.clipboard.writeText" in texto


def test_historico_global_exibe_nota_fiscal_comum_sem_mascara(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/entrada", data=_dados_entrada())  # dados_nota = "NF 555"

    texto = cliente.get("/historico").text

    assert "NF 555" in texto
    assert "consultaRecaptcha" not in texto


def test_historico_global_nao_mascara_chave_com_tamanho_errado(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/entrada", data=_dados_entrada(dados_nota=CHAVE_NFE_43))

    texto = cliente.get("/historico").text

    assert CHAVE_NFE_43 in texto
    assert "consultaRecaptcha" not in texto

"""Testes HTTP das rotas de Insumos: proteção por login e rastreabilidade do responsável.

O usuário responsável vem do cookie access_token (obter_usuario_atual), nunca do corpo
da requisição. Por isso o campo manual 'tecnico' não existe mais nos schemas.
"""
import re

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao

from tests.conftest import SENHA


def _cadastrar(cliente, codigo_barras: str = "PARAF-M6", estoque_minimo: int = 5, nome: str = "Parafuso M6"):
    return cliente.post(
        "/insumos",
        json={"codigo_barras": codigo_barras, "nome": nome, "categoria": "Fixadores", "estoque_minimo": estoque_minimo},
    )


def test_cadastro_sem_login_retorna_401_e_nao_grava(cliente, insumos):
    resposta = _cadastrar(cliente)

    assert resposta.status_code == 401
    assert insumos.buscar_por_codigo_barras("PARAF-M6") is None


def test_cadastro_autenticado_grava_id_do_usuario_logado(cliente, logar, insumos, usuarios):
    logar("joao")

    resposta = _cadastrar(cliente)

    assert resposta.status_code == 201
    dono = usuarios.buscar_por_username("joao")
    assert insumos.buscar_por_codigo_barras("PARAF-M6").cadastrado_por_id == dono.id


def test_listagem_exige_login(cliente):
    assert cliente.get("/insumos").status_code == 401


def test_listagem_autenticada_retorna_insumos(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.get("/insumos")

    assert resposta.status_code == 200
    assert resposta.json()[0]["codigo_barras"] == "PARAF-M6"


def test_consulta_exige_login(cliente):
    assert cliente.get("/insumos/PARAF-M6").status_code == 401


def test_consulta_de_insumo_inexistente_retorna_404(cliente, logar):
    logar("joao")

    assert cliente.get("/insumos/NAO-EXISTE").status_code == 404


def test_remocao_exige_login(cliente):
    assert cliente.delete("/insumos/PARAF-M6").status_code == 401


def test_entrada_grava_id_do_usuario_logado_e_ignora_campos_extras(cliente, logar, insumos, usuarios):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post(
        "/insumos/entrada",
        json={"codigo_barras": "PARAF-M6", "quantidade": 10, "tecnico": "Fulano"},
    )

    assert resposta.status_code == 200
    assert "tecnico" not in resposta.json()
    movimentacao = insumos.listar_movimentacoes_por_codigo_barras("PARAF-M6")[0]
    assert movimentacao.usuario_id == usuarios.buscar_por_username("joao").id


def test_entrada_sem_login_retorna_401(cliente):
    resposta = cliente.post("/insumos/entrada", json={"codigo_barras": "PARAF-M6", "quantidade": 1})

    assert resposta.status_code == 401


def test_saida_grava_id_do_usuario_logado_e_diminui_saldo(cliente, logar, insumos, usuarios):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/insumos/entrada", json={"codigo_barras": "PARAF-M6", "quantidade": 10})

    resposta = cliente.post("/insumos/saida", json={"codigo_barras": "PARAF-M6", "quantidade": 4})

    assert resposta.status_code == 200
    assert resposta.json()["tipo"] == "SAIDA"
    assert "tecnico" not in resposta.json()
    assert insumos.buscar_por_codigo_barras("PARAF-M6").saldo == 6
    saida = insumos.listar_movimentacoes_por_codigo_barras("PARAF-M6")[0]
    assert saida.usuario_id == usuarios.buscar_por_username("joao").id


def test_saida_com_campo_tecnico_manual_nao_e_mais_aceita_como_responsavel(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)
    cliente.post("/insumos/entrada", json={"codigo_barras": "PARAF-M6", "quantidade": 3})

    cliente.post("/insumos/saida", json={"codigo_barras": "PARAF-M6", "quantidade": 1, "tecnico": "Falso"})

    saida = insumos.listar_movimentacoes_por_codigo_barras("PARAF-M6")[0]
    assert saida.usuario_id is not None
    assert not hasattr(saida, "tecnico")


def test_saida_sem_login_retorna_401(cliente):
    resposta = cliente.post("/insumos/saida", json={"codigo_barras": "PARAF-M6", "quantidade": 1})

    assert resposta.status_code == 401


def test_saida_maior_que_saldo_retorna_400(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.post("/insumos/saida", json={"codigo_barras": "PARAF-M6", "quantidade": 1})

    assert resposta.status_code == 400


def test_senha_nao_aparece_em_respostas_de_insumos(cliente, logar):
    logar("joao")

    assert SENHA not in cliente.get("/insumos").text



def test_consulta_de_insumo_cadastrado_retorna_dados(cliente, logar):
    logar("joao")
    _cadastrar(cliente, estoque_minimo=3)

    resposta = cliente.get("/insumos/PARAF-M6")

    assert resposta.status_code == 200
    assert resposta.json() == {
        "codigo_barras": "PARAF-M6",
        "nome": "Parafuso M6",
        "categoria": "Fixadores",
        "estoque_minimo": 3,
        "saldo": 0,
    }


def test_cadastro_de_codigo_barras_duplicado_retorna_409(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = _cadastrar(cliente)

    assert resposta.status_code == 409
    assert "Já existe um insumo com código de barras 'PARAF-M6'." == resposta.json()["detail"]


def test_remocao_de_insumo_existente_retorna_204_e_apaga_do_repositorio(cliente, logar, insumos):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.delete("/insumos/PARAF-M6")

    assert resposta.status_code == 204
    assert insumos.buscar_por_codigo_barras("PARAF-M6") is None


def test_remocao_de_insumo_inexistente_retorna_404(cliente, logar):
    logar("joao")

    resposta = cliente.delete("/insumos/NAO-EXISTE")

    assert resposta.status_code == 404


# ---------- Histórico de movimentações (modal) ----------


# ---------- Busca reativa de insumos ----------


def test_busca_ui_exige_login(cliente):
    assert cliente.get("/insumos/busca/ui", params={"busca": "cabo"}).status_code == 401


def test_busca_ui_filtra_por_codigo_barras_e_devolve_somente_a_tabela(cliente, logar):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6")
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede")

    resposta = cliente.get("/insumos/busca/ui", params={"busca": "cabo-"})

    assert resposta.status_code == 200
    assert "<html" not in resposta.text
    assert 'id="tabela-insumos"' in resposta.text
    assert "CABO-CAT6" in resposta.text
    assert "PARAF-M6" not in resposta.text


def test_busca_ui_filtra_por_nome_ignorando_caixa(cliente, logar):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6")
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede")

    resposta = cliente.get("/insumos/busca/ui", params={"busca": "PARAFUSO"})

    assert "PARAF-M6" in resposta.text
    assert "CABO-CAT6" not in resposta.text


def test_busca_ui_sem_correspondencia_mostra_mensagem(cliente, logar):
    logar("joao")
    _cadastrar(cliente)

    resposta = cliente.get("/insumos/busca/ui", params={"busca": "inexistente"})

    assert resposta.status_code == 200
    assert "Nenhum insumo encontrado" in resposta.text


def test_busca_ui_sem_termo_devolve_todos_os_insumos(cliente, logar):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6")
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede")

    resposta = cliente.get("/insumos/busca/ui", params={"busca": ""})

    assert "PARAF-M6" in resposta.text
    assert "CABO-CAT6" in resposta.text


# ---------- Modal de detalhes do insumo ----------


def test_detalhes_ui_exigem_login(cliente, insumos):
    assert cliente.get("/insumos/PARAF-M6/detalhes/ui").status_code == 401


def test_detalhes_ui_renderiza_modal_com_insumo_e_notas_fiscais(cliente, logar, insumos):
    logar("joao")
    insumos.salvar(
        Insumo(
            codigo_barras="PARAF-M6",
            nome="Parafuso M6",
            categoria="Fixadores",
            estoque_minimo=5,
            imagem_url="https://example.com/parafuso.jpg",
        )
    )
    insumos.registrar_movimentacao(
        Movimentacao(
            codigo_barras="PARAF-M6",
            tipo=TipoMovimentacao.ENTRADA,
            quantidade=10,
            dados_nota="12345678901234567890123456789012345678901234",
            usuario_nome="João Silva",
        )
    )
    insumos.registrar_movimentacao(
        Movimentacao(
            codigo_barras="PARAF-M6",
            tipo=TipoMovimentacao.SAIDA,
            quantidade=2,
            dados_nota=None,
        )
    )

    resposta = cliente.get("/insumos/PARAF-M6/detalhes/ui")

    assert resposta.status_code == 200
    assert "<html" not in resposta.text
    assert 'id="modal-detalhes-insumo"' in resposta.text
    assert "Parafuso M6" in resposta.text
    assert "PARAF-M6" in resposta.text
    assert "https://example.com/parafuso.jpg" in resposta.text
    assert "Notas Fiscais Registradas" in resposta.text
    assert "123456789012...1234" in resposta.text
    assert "SEFAZ" in resposta.text
    assert "Copiar" in resposta.text


def test_detalhes_ui_insumo_inexistente_retorna_404(cliente, logar):
    logar("joao")

    resposta = cliente.get("/insumos/NAO-EXISTE/detalhes/ui")

    assert resposta.status_code == 404


def test_dashboard_aplica_busca_na_tabela_e_preenche_o_campo(cliente, logar):
    logar("joao")
    _cadastrar(cliente, codigo_barras="PARAF-M6", nome="Parafuso M6")
    _cadastrar(cliente, codigo_barras="CABO-CAT6", nome="Cabo de Rede")

    resposta = cliente.get("/", params={"busca": "cabo"})

    assert resposta.status_code == 200
    assert "CABO-CAT6" in resposta.text
    assert "PARAF-M6" not in resposta.text
    assert 'value="cabo"' in resposta.text


def test_dashboard_exibe_campo_de_busca_reativo(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'type="search"' in texto
    assert 'hx-get="/insumos/busca/ui"' in texto
    assert 'hx-trigger="keyup changed delay:500ms, search"' in texto
    assert 'hx-target="#tabela-estoque"' in texto



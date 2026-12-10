"""Testes dos casos de uso de Insumos com rastreabilidade do usuário responsável.

Cadastro, entrada e saída gravam o id do usuário logado. Não existe mais campo
manual de técnico.
"""
import pytest

from src.domain.exceptions import (
    EstoqueInsuficienteError,
    InsumoComSaldoError,
    InsumoJaExisteError,
    InsumoNaoEncontradoError,
)
from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.domain.usuario import Usuario
from src.infrastructure.in_memory_repository import FakeInsumoRepository
from src.use_cases.atualizar_imagem_insumo import AtualizarImagemInsumo
from src.use_cases.cadastrar_novo_insumo import CadastrarNovoInsumo
from src.use_cases.consultar_historico_insumo import ConsultarHistoricoInsumo
from src.use_cases.deletar_insumo import DeletarInsumo
from src.use_cases.editar_insumo import EditarInsumo
from src.use_cases.listar_insumos import ListarInsumos
from src.use_cases.listar_todas_movimentacoes import ListarTodasMovimentacoes
from src.use_cases.registrar_entrada_de_estoque import RegistrarEntradaDeEstoque
from src.use_cases.registrar_saida_para_uso import RegistrarSaidaParaUso
from src.domain.categorias import CATEGORIAS_PADRONIZADAS

HASH_VALIDO = "$2b$12$" + "a" * 53
CODIGO_BARRAS = "PARAF-M6"


def _usuario_logado(id_usuario: int = 7) -> Usuario:
    return Usuario(
        id=id_usuario,
        username="joao",
        nome_completo="João Silva",
        senha_hash=HASH_VALIDO,
        precisa_trocar_senha=False,
    )


def _repo_com_insumo(saldo: int = 0) -> FakeInsumoRepository:
    repo = FakeInsumoRepository()
    CadastrarNovoInsumo(repo).executar(
        usuario_logado=_usuario_logado(),
        codigo_barras=CODIGO_BARRAS,
        nome="Parafuso M6",
        categoria="Fixadores",
        estoque_minimo=5,
    )
    if saldo:
        repo.buscar_por_codigo_barras(CODIGO_BARRAS).adicionar_quantidade(saldo)
    return repo


# ---------- CadastrarNovoInsumo ----------


def test_cadastro_registra_id_de_quem_cadastrou():
    repo = FakeInsumoRepository()

    insumo = CadastrarNovoInsumo(repo).executar(
        usuario_logado=_usuario_logado(7),
        codigo_barras=CODIGO_BARRAS,
        nome="Parafuso M6",
        categoria="Fixadores",
        estoque_minimo=5,
    )

    assert insumo.cadastrado_por_id == 7
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).cadastrado_por_id == 7


def test_cadastro_de_codigo_barras_existente_levanta_erro_sem_sobrescrever():
    repo = _repo_com_insumo()

    with pytest.raises(InsumoJaExisteError):
        CadastrarNovoInsumo(repo).executar(
            usuario_logado=_usuario_logado(9),
            codigo_barras=CODIGO_BARRAS,
            nome="Outro",
            categoria="Outra",
            estoque_minimo=1,
        )

    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).nome == "Parafuso M6"


# ---------- RegistrarEntradaDeEstoque ----------


def test_entrada_registra_id_do_usuario_na_movimentacao():
    repo = _repo_com_insumo()

    RegistrarEntradaDeEstoque(repo).executar(
        usuario_logado=_usuario_logado(7), codigo_barras=CODIGO_BARRAS, quantidade=10
    )

    movimentacao = repo.listar_movimentacoes_por_codigo_barras(CODIGO_BARRAS)[0]
    assert movimentacao.tipo == TipoMovimentacao.ENTRADA
    assert movimentacao.usuario_id == 7
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).saldo == 10


def test_entrada_de_insumo_inexistente_levanta_erro():
    with pytest.raises(InsumoNaoEncontradoError):
        RegistrarEntradaDeEstoque(FakeInsumoRepository()).executar(
            usuario_logado=_usuario_logado(), codigo_barras="NAO-EXISTE", quantidade=1
        )


# ---------- RegistrarSaidaParaUso ----------


def test_saida_registra_id_do_usuario_e_diminui_saldo():
    repo = _repo_com_insumo(saldo=10)

    RegistrarSaidaParaUso(repo).executar(
        usuario_logado=_usuario_logado(7), codigo_barras=CODIGO_BARRAS, quantidade=4, observacoes="Chamado 42"
    )

    movimentacao = repo.listar_movimentacoes_por_codigo_barras(CODIGO_BARRAS)[0]
    assert movimentacao.tipo == TipoMovimentacao.SAIDA
    assert movimentacao.usuario_id == 7
    assert movimentacao.observacoes == "Chamado 42"
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).saldo == 6


def test_saida_maior_que_saldo_nao_movimenta_nem_registra():
    repo = _repo_com_insumo(saldo=2)

    with pytest.raises(EstoqueInsuficienteError):
        RegistrarSaidaParaUso(repo).executar(
            usuario_logado=_usuario_logado(), codigo_barras=CODIGO_BARRAS, quantidade=5
        )

    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).saldo == 2
    assert repo.listar_movimentacoes_por_codigo_barras(CODIGO_BARRAS) == []


def test_saida_de_insumo_inexistente_levanta_erro():
    with pytest.raises(InsumoNaoEncontradoError):
        RegistrarSaidaParaUso(FakeInsumoRepository()).executar(
            usuario_logado=_usuario_logado(), codigo_barras="NAO-EXISTE", quantidade=1
        )


def _repo_com_catalogo() -> FakeInsumoRepository:
    repo = FakeInsumoRepository()
    for codigo_barras, nome in [
        ("PARAF-M6", "Parafuso M6"),
        ("CABO-CAT6", "Cabo de Rede Cat6"),
        ("FITA-ISO", "Fita Isolante"),
    ]:
        repo.salvar(Insumo(codigo_barras=codigo_barras, nome=nome, categoria="Geral", estoque_minimo=1))
    return repo


# ---------- ConsultarHistoricoInsumo ----------


def test_historico_devolve_movimentacoes_da_mais_recente_para_a_mais_antiga():
    repo = _repo_com_insumo(saldo=10)
    RegistrarSaidaParaUso(repo).executar(usuario_logado=_usuario_logado(7), codigo_barras=CODIGO_BARRAS, quantidade=4)
    RegistrarEntradaDeEstoque(repo).executar(usuario_logado=_usuario_logado(7), codigo_barras=CODIGO_BARRAS, quantidade=2)

    historico = ConsultarHistoricoInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)

    assert [(m.tipo, m.quantidade) for m in historico] == [
        (TipoMovimentacao.ENTRADA, 2),
        (TipoMovimentacao.SAIDA, 4),
    ]


def test_historico_registra_data_e_hora_de_cada_movimentacao():
    repo = _repo_com_insumo(saldo=10)
    RegistrarEntradaDeEstoque(repo).executar(usuario_logado=_usuario_logado(), codigo_barras=CODIGO_BARRAS, quantidade=1)

    [movimentacao] = ConsultarHistoricoInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)

    assert movimentacao.criado_em is not None


def test_historico_de_insumo_sem_movimentacoes_devolve_lista_vazia():
    assert ConsultarHistoricoInsumo(_repo_com_insumo()).executar(codigo_barras=CODIGO_BARRAS) == []


def test_historico_nao_inclui_movimentacoes_de_outros_codigos():
    repo = _repo_com_insumo(saldo=10)
    repo.registrar_movimentacao(Movimentacao(codigo_barras="OUTRO", tipo=TipoMovimentacao.ENTRADA, quantidade=9))

    assert ConsultarHistoricoInsumo(repo).executar(codigo_barras=CODIGO_BARRAS) == []


def test_historico_de_insumo_inexistente_levanta_erro():
    with pytest.raises(InsumoNaoEncontradoError):
        ConsultarHistoricoInsumo(FakeInsumoRepository()).executar(codigo_barras="NAO-EXISTE")


# ---------- ListarInsumos com busca ----------


def test_listar_sem_busca_devolve_todos_os_insumos_ordenados_por_codigo_barras():
    insumos = ListarInsumos(_repo_com_catalogo()).executar()

    assert [i.codigo_barras for i in insumos] == ["CABO-CAT6", "FITA-ISO", "PARAF-M6"]


def test_busca_filtra_por_codigo_barras_ignorando_caixa():
    insumos = ListarInsumos(_repo_com_catalogo()).executar(busca="paraf")

    assert [i.codigo_barras for i in insumos] == ["PARAF-M6"]


def test_busca_filtra_por_nome_ignorando_caixa():
    insumos = ListarInsumos(_repo_com_catalogo()).executar(busca="ISOLANTE")

    assert [i.codigo_barras for i in insumos] == ["FITA-ISO"]


def test_busca_sem_correspondencia_devolve_lista_vazia():
    assert ListarInsumos(_repo_com_catalogo()).executar(busca="xyz") == []


def test_busca_somente_com_espacos_equivale_a_listar_todos():
    insumos = ListarInsumos(_repo_com_catalogo()).executar(busca="   ")

    assert len(insumos) == 3


# ---------- AtualizarImagemInsumo ----------


def test_atualizar_imagem_grava_url_no_repositorio():
    repo = _repo_com_insumo()

    insumo = AtualizarImagemInsumo(repo).executar(
        codigo_barras=CODIGO_BARRAS, imagem_url="/uploads/PARAF-M6.jpg"
    )

    assert insumo.imagem_url == "/uploads/PARAF-M6.jpg"
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).imagem_url == "/uploads/PARAF-M6.jpg"


def test_atualizar_imagem_substitui_url_anterior():
    repo = _repo_com_insumo()
    AtualizarImagemInsumo(repo).executar(
        codigo_barras=CODIGO_BARRAS, imagem_url="/uploads/PARAF-M6-v1.jpg"
    )

    insumo = AtualizarImagemInsumo(repo).executar(
        codigo_barras=CODIGO_BARRAS, imagem_url="/uploads/PARAF-M6-v2.jpg"
    )

    assert insumo.imagem_url == "/uploads/PARAF-M6-v2.jpg"
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).imagem_url == "/uploads/PARAF-M6-v2.jpg"


def test_atualizar_imagem_insumo_inexistente_levanta_erro():
    with pytest.raises(InsumoNaoEncontradoError):
        AtualizarImagemInsumo(FakeInsumoRepository()).executar(
            codigo_barras="NAO-EXISTE", imagem_url="/uploads/nao-existe.jpg"
        )


# ---------- EditarInsumo ----------


def test_editar_insumo_atualiza_nome_categoria_e_estoque_minimo():
    repo = _repo_com_insumo()

    insumo = EditarInsumo(repo).executar(
        codigo_barras=CODIGO_BARRAS,
        nome="Parafuso M6 Reforçado",
        categoria="Cabos",
        estoque_minimo=8,
    )

    assert insumo.nome == "Parafuso M6 Reforçado"
    assert insumo.categoria == "Cabos"
    assert insumo.estoque_minimo == 8
    persistido = repo.buscar_por_codigo_barras(CODIGO_BARRAS)
    assert persistido.nome == "Parafuso M6 Reforçado"
    assert persistido.categoria == "Cabos"
    assert persistido.estoque_minimo == 8


def test_editar_insumo_preserva_saldo_e_codigo_de_barras():
    repo = _repo_com_insumo(saldo=10)

    insumo = EditarInsumo(repo).executar(
        codigo_barras=CODIGO_BARRAS, nome="Novo Nome", categoria="Cabos", estoque_minimo=3
    )

    assert insumo.codigo_barras == CODIGO_BARRAS
    assert insumo.saldo == 10


def test_editar_insumo_inexistente_levanta_erro():
    with pytest.raises(InsumoNaoEncontradoError):
        EditarInsumo(FakeInsumoRepository()).executar(
            codigo_barras="NAO-EXISTE", nome="X", categoria="Cabos", estoque_minimo=1
        )


def test_editar_insumo_com_nome_vazio_levanta_erro_sem_alterar():
    repo = _repo_com_insumo()

    with pytest.raises(ValueError, match="nome"):
        EditarInsumo(repo).executar(
            codigo_barras=CODIGO_BARRAS, nome="   ", categoria="Cabos", estoque_minimo=1
        )
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).nome == "Parafuso M6"


def test_editar_insumo_com_categoria_vazia_levanta_erro_sem_alterar():
    repo = _repo_com_insumo()

    with pytest.raises(ValueError, match="categoria"):
        EditarInsumo(repo).executar(
            codigo_barras=CODIGO_BARRAS, nome="X", categoria="  ", estoque_minimo=1
        )
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).categoria == "Fixadores"


def test_editar_insumo_com_estoque_minimo_negativo_levanta_erro_sem_alterar():
    repo = _repo_com_insumo()

    with pytest.raises(ValueError, match="negativo"):
        EditarInsumo(repo).executar(
            codigo_barras=CODIGO_BARRAS, nome="X", categoria="Cabos", estoque_minimo=-1
        )
    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).estoque_minimo == 5


def test_editar_aceita_categoria_padronizada_do_catalogo():
    repo = _repo_com_insumo()

    for categoria in CATEGORIAS_PADRONIZADAS:
        EditarInsumo(repo).executar(
            codigo_barras=CODIGO_BARRAS, nome="Item", categoria=categoria, estoque_minimo=1
        )
        assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).categoria == categoria


# ---------- DeletarInsumo (soft delete) ----------


def test_deletar_insumo_sem_saldo_marca_como_inativo_e_libera_codigo():
    repo = _repo_com_insumo()

    DeletarInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)

    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS) is None
    assert ListarInsumos(repo).executar() == []
    tombstones = [i for i in repo._insumos.values() if not i.ativo]
    assert len(tombstones) == 1
    assert tombstones[0].codigo_barras.startswith(CODIGO_BARRAS)


def test_deletar_insumo_preserva_historico_e_aponta_para_novo_codigo():
    repo = _repo_com_insumo()
    repo.registrar_movimentacao(
        Movimentacao(codigo_barras=CODIGO_BARRAS, tipo=TipoMovimentacao.ENTRADA, quantidade=3)
    )

    DeletarInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)

    historico = ListarTodasMovimentacoes(repo).executar()
    assert len(historico) == 1
    # A movimentação continua listada e preserva o nome do item através do novo código.
    assert historico[0].nome_item == "Parafuso M6"


def test_deletar_insumo_com_saldo_maior_que_zero_levanta_erro():
    repo = _repo_com_insumo(saldo=5)

    with pytest.raises(InsumoComSaldoError, match="Zere o estoque"):
        DeletarInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)

    assert repo.buscar_por_codigo_barras(CODIGO_BARRAS).saldo == 5
    assert ListarInsumos(repo).executar() != []


def test_deletar_insumo_inexistente_levanta_erro():
    with pytest.raises(InsumoNaoEncontradoError):
        DeletarInsumo(FakeInsumoRepository()).executar(codigo_barras="NAO-EXISTE")


def test_deletar_mesmo_codigo_duas_vezes_no_mesmo_dia_nao_quebra_unicidade():
    repo = FakeInsumoRepository()
    CadastrarNovoInsumo(repo).executar(
        usuario_logado=_usuario_logado(), codigo_barras=CODIGO_BARRAS, nome="Item", categoria="Cabos", estoque_minimo=1
    )
    DeletarInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)
    CadastrarNovoInsumo(repo).executar(
        usuario_logado=_usuario_logado(), codigo_barras=CODIGO_BARRAS, nome="Item de novo", categoria="Cabos", estoque_minimo=1
    )

    DeletarInsumo(repo).executar(codigo_barras=CODIGO_BARRAS)

    inativos = [i for i in repo._insumos.values() if not i.ativo]
    ativos = [i for i in repo._insumos.values() if i.ativo]
    assert len(inativos) == 2
    assert len(ativos) == 0
    codigos = {i.codigo_barras for i in inativos}
    assert len(codigos) == 2  # sufixos de data distintos garantem unicidade
    assert ListarInsumos(repo).executar() == []


def test_deletar_no_repositorio_de_codigo_inexistente_nao_levanta():
    # Ramo defensivo do repositório: chamada direta com código ausente apenas retorna.
    repo = FakeInsumoRepository()

    assert repo.deletar_por_codigo_barras("NAO-EXISTE") is None
    assert repo.listar_todos() == []

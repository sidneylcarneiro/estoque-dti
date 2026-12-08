"""Testes dos casos de uso de Insumos com rastreabilidade do usuário responsável.

Cadastro, entrada e saída gravam o id do usuário logado. Não existe mais campo
manual de técnico.
"""
import pytest

from src.domain.exceptions import (
    EstoqueInsuficienteError,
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
from src.use_cases.listar_insumos import ListarInsumos
from src.use_cases.registrar_entrada_de_estoque import RegistrarEntradaDeEstoque
from src.use_cases.registrar_saida_para_uso import RegistrarSaidaParaUso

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

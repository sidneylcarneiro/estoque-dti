"""Testes dos dados fiscais da compra (data de recebimento e nota fiscal) e do nome do item no histórico."""
from datetime import date

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.domain.usuario import Usuario
from src.infrastructure.in_memory_repository import FakeInsumoRepository
from src.use_cases.listar_todas_movimentacoes import ListarTodasMovimentacoes
from src.use_cases.registrar_entrada_de_estoque import RegistrarEntradaDeEstoque

HASH_VALIDO = "$2b$12$" + "a" * 53


def _usuario_logado() -> Usuario:
    return Usuario(
        id=7,
        username="joao",
        nome_completo="João Silva",
        senha_hash=HASH_VALIDO,
        precisa_trocar_senha=False,
    )


def _repo_com_insumo() -> FakeInsumoRepository:
    repo = FakeInsumoRepository()
    repo.salvar(Insumo(codigo_barras="PARAF-M6", nome="Parafuso M6", categoria="Fixadores", estoque_minimo=1))
    return repo


def test_movimentacao_dados_fiscais_e_nome_do_item_sao_opcionais():
    movimentacao = Movimentacao(codigo_barras="PARAF-M6", tipo=TipoMovimentacao.SAIDA, quantidade=1)

    assert movimentacao.data_recebimento is None
    assert movimentacao.dados_nota is None
    assert movimentacao.nome_item is None


def test_entrada_registra_data_de_recebimento_e_dados_da_nota():
    repo = _repo_com_insumo()

    RegistrarEntradaDeEstoque(repo).executar(
        usuario_logado=_usuario_logado(),
        codigo_barras="PARAF-M6",
        quantidade=5,
        observacoes="  Reposição  ",
        data_recebimento=date(2026, 9, 10),
        dados_nota="  NF 555  ",
    )

    [movimentacao] = repo.listar_movimentacoes_por_codigo_barras("PARAF-M6")
    assert movimentacao.data_recebimento == date(2026, 9, 10)
    assert movimentacao.dados_nota == "NF 555"
    assert movimentacao.observacoes == "Reposição"


def test_entrada_sem_dados_fiscais_deixa_os_campos_vazios():
    repo = _repo_com_insumo()

    RegistrarEntradaDeEstoque(repo).executar(usuario_logado=_usuario_logado(), codigo_barras="PARAF-M6", quantidade=2)

    [movimentacao] = repo.listar_movimentacoes_por_codigo_barras("PARAF-M6")
    assert movimentacao.data_recebimento is None
    assert movimentacao.dados_nota is None


def test_historico_geral_traz_o_nome_do_item_de_cada_movimentacao():
    repo = _repo_com_insumo()
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo de Rede", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="SEM-CADASTRO", tipo=TipoMovimentacao.SAIDA, quantidade=1))

    nomes = [m.nome_item for m in ListarTodasMovimentacoes(repo).executar()]

    assert sorted(nomes, key=lambda nome: nome or "") == [None, "Cabo de Rede"]

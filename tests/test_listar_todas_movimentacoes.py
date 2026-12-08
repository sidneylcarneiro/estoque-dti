"""Testes do caso de uso ListarTodasMovimentacoes (histórico geral de todos os insumos)."""
from datetime import datetime, timezone

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.infrastructure.in_memory_repository import FakeInsumoRepository
from src.use_cases.listar_todas_movimentacoes import ListarTodasMovimentacoes


def _repo() -> FakeInsumoRepository:
    repo = FakeInsumoRepository()
    repo.salvar(Insumo(codigo_barras="PARAF-M6", nome="Parafuso M6", categoria="Fixadores", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="CABO-CAT6", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    return repo


def test_lista_movimentacoes_de_todos_os_insumos_da_mais_recente_para_a_mais_antiga():
    repo = _repo()
    antiga = Movimentacao(
        codigo_barras="PARAF-M6",
        tipo=TipoMovimentacao.ENTRADA,
        quantidade=5,
        criado_em=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    recente = Movimentacao(
        codigo_barras="CABO-CAT6",
        tipo=TipoMovimentacao.SAIDA,
        quantidade=2,
        criado_em=datetime(2024, 2, 1, tzinfo=timezone.utc),
    )
    repo.registrar_movimentacao(antiga)
    repo.registrar_movimentacao(recente)

    resultado = ListarTodasMovimentacoes(repo).executar()

    assert [m.codigo_barras for m in resultado] == ["CABO-CAT6", "PARAF-M6"]


def test_lista_vazia_quando_nao_ha_movimentacoes():
    assert ListarTodasMovimentacoes(_repo()).executar() == []

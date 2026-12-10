"""Caso de uso: excluir logicamente (soft delete) um insumo do catálogo pelo código de barras.

Regras de negócio:
- Um insumo com saldo em estoque não pode ser excluído: é preciso zerar o estoque antes.
- A exclusão nunca apaga a linha: o item é marcado como ``ativo = False`` e o código
  de barras recebe o sufixo ``_DDMMYYYY`` (liberando o código original). O histórico
  de movimentações é preservado e re-apontado para o novo código, mantendo a FK íntegra.
"""
from src.domain.exceptions import InsumoComSaldoError, InsumoNaoEncontradoError
from src.interfaces.repository import InsumoRepositoryInterface


class DeletarInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, codigo_barras: str) -> None:
        insumo = self._repositorio.buscar_por_codigo_barras(codigo_barras)
        if insumo is None:
            raise InsumoNaoEncontradoError(f"Insumo com código de barras '{codigo_barras}' não encontrado.")
        if insumo.saldo > 0:
            raise InsumoComSaldoError(
                "Não é possível excluir um insumo com saldo em estoque. "
                "Zere o estoque antes de excluir."
            )
        self._repositorio.deletar_por_codigo_barras(codigo_barras)

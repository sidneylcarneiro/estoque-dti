"""Caso de uso: listar o histórico geral de movimentações de todos os insumos."""
from typing import List

from src.domain.movimentacao import Movimentacao
from src.interfaces.repository import InsumoRepositoryInterface


class ListarTodasMovimentacoes:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self) -> List[Movimentacao]:
        return self._repositorio.listar_todas_movimentacoes()

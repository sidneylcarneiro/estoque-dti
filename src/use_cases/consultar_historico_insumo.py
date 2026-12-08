"""Caso de uso: consultar o histórico de movimentações (auditoria) de um insumo."""
from typing import List

from src.domain.exceptions import InsumoNaoEncontradoError
from src.domain.movimentacao import Movimentacao
from src.interfaces.repository import InsumoRepositoryInterface


class ConsultarHistoricoInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, codigo_barras: str) -> List[Movimentacao]:
        if self._repositorio.buscar_por_codigo_barras(codigo_barras) is None:
            raise InsumoNaoEncontradoError(f"Insumo com código de barras '{codigo_barras}' não encontrado.")
        return self._repositorio.listar_movimentacoes_por_codigo_barras(codigo_barras)

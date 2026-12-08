"""Caso de uso: consultar os detalhes e o saldo de um insumo pelo código de barras."""
from src.domain.exceptions import InsumoNaoEncontradoError
from src.domain.insumo import Insumo
from src.interfaces.repository import InsumoRepositoryInterface


class ConsultarInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, codigo_barras: str) -> Insumo:
        insumo = self._repositorio.buscar_por_codigo_barras(codigo_barras)
        if insumo is None:
            raise InsumoNaoEncontradoError(f"Insumo com código de barras '{codigo_barras}' não encontrado.")
        return insumo

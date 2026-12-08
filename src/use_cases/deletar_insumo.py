"""Caso de uso: remover um insumo do catálogo pelo código de barras."""
from src.domain.exceptions import InsumoNaoEncontradoError
from src.interfaces.repository import InsumoRepositoryInterface


class DeletarInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, codigo_barras: str) -> None:
        if self._repositorio.buscar_por_codigo_barras(codigo_barras) is None:
            raise InsumoNaoEncontradoError(f"Insumo com código de barras '{codigo_barras}' não encontrado.")
        self._repositorio.deletar_por_codigo_barras(codigo_barras)

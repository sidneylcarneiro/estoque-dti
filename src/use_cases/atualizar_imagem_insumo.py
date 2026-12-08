"""Caso de uso: atualizar a URL da imagem de um insumo existente."""
from src.domain.exceptions import InsumoNaoEncontradoError
from src.interfaces.repository import InsumoRepositoryInterface


class AtualizarImagemInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, codigo_barras: str, imagem_url: str):
        insumo = self._repositorio.buscar_por_codigo_barras(codigo_barras)
        if insumo is None:
            raise InsumoNaoEncontradoError(
                f"Insumo com código de barras '{codigo_barras}' não encontrado."
            )
        insumo.imagem_url = imagem_url
        self._repositorio.atualizar(insumo)
        return insumo
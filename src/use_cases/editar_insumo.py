"""Caso de uso: editar os dados cadastrais de um insumo existente.

Permite alterar ``nome``, ``categoria`` e ``estoque_minimo`` de um insumo ativo.
O código de barras é imutável (identifica o item e é a chave do repositório).
"""
from src.domain.exceptions import InsumoNaoEncontradoError
from src.domain.insumo import Insumo
from src.interfaces.repository import InsumoRepositoryInterface


class EditarInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(
        self,
        codigo_barras: str,
        nome: str,
        categoria: str,
        estoque_minimo: int,
    ) -> Insumo:
        insumo = self._repositorio.buscar_por_codigo_barras(codigo_barras)
        if insumo is None:
            raise InsumoNaoEncontradoError(
                f"Insumo com código de barras '{codigo_barras}' não encontrado."
            )

        nome_normalizado = nome.strip()
        categoria_normalizada = categoria.strip()
        if not nome_normalizado:
            raise ValueError("O campo 'nome' é obrigatório.")
        if not categoria_normalizada:
            raise ValueError("O campo 'categoria' é obrigatório.")
        if estoque_minimo < 0:
            raise ValueError("O estoque mínimo não pode ser negativo.")

        insumo.nome = nome_normalizado
        insumo.categoria = categoria_normalizada
        insumo.estoque_minimo = estoque_minimo
        self._repositorio.atualizar(insumo)
        return insumo
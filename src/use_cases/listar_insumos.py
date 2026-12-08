"""Caso de uso: listar todos os insumos cadastrados com seus saldos."""
from typing import List, Optional

from src.domain.insumo import Insumo
from src.interfaces.repository import InsumoRepositoryInterface


class ListarInsumos:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, busca: Optional[str] = None) -> List[Insumo]:
        # Espaços nas pontas são ignorados; busca vazia equivale a listar todos.
        termo = (busca or "").strip() or None
        return self._repositorio.listar_todos(busca=termo)

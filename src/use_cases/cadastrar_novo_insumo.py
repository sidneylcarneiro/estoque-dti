"""Caso de uso: cadastrar um novo insumo no catálogo com saldo inicial zero."""
from typing import Optional

from src.domain.exceptions import InsumoJaExisteError
from src.domain.insumo import Insumo
from src.domain.usuario import Usuario
from src.interfaces.repository import InsumoRepositoryInterface


class CadastrarNovoInsumo:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(
        self,
        usuario_logado: Usuario,
        codigo_barras: str,
        nome: str,
        categoria: str,
        estoque_minimo: int,
        imagem_url: Optional[str] = None,
    ) -> Insumo:
        if self._repositorio.buscar_por_codigo_barras(codigo_barras) is not None:
            raise InsumoJaExisteError(f"Já existe um insumo com código de barras '{codigo_barras}'.")

        insumo = Insumo(
            codigo_barras=codigo_barras,
            nome=nome,
            categoria=categoria,
            estoque_minimo=estoque_minimo,
            cadastrado_por_id=usuario_logado.id,
            imagem_url=imagem_url,
        )
        self._repositorio.salvar(insumo)
        return insumo

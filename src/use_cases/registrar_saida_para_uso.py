"""Caso de uso: registrar saída de insumo para uso por um técnico."""
from typing import Optional

from src.domain.exceptions import InsumoNaoEncontradoError
from src.domain.movimentacao import Movimentacao, TipoMovimentacao, normalizar_texto
from src.domain.usuario import Usuario
from src.interfaces.repository import InsumoRepositoryInterface


class RegistrarSaidaParaUso:
    def __init__(self, repositorio: InsumoRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(
        self,
        usuario_logado: Usuario,
        codigo_barras: str,
        quantidade: int,
        observacoes: Optional[str] = None,
    ) -> None:
        insumo = self._repositorio.buscar_por_codigo_barras(codigo_barras)
        if insumo is None:
            raise InsumoNaoEncontradoError(f"Insumo com código de barras '{codigo_barras}' não encontrado.")

        insumo.remover_quantidade(quantidade)
        self._repositorio.salvar(insumo)
        self._repositorio.registrar_movimentacao(
            Movimentacao(
                codigo_barras=codigo_barras,
                tipo=TipoMovimentacao.SAIDA,
                quantidade=quantidade,
                usuario_id=usuario_logado.id,
                observacoes=normalizar_texto(observacoes),
            )
        )

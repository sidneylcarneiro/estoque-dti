"""Contratos de repositório do Bounded Context Gestão de Insumos."""
from abc import ABC, abstractmethod
from typing import List, Optional

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao


class InsumoRepositoryInterface(ABC):
    """Porta de persistência para a entidade Insumo.

    Implementações concretas (em memória, banco de dados, etc.) devem
    satisfazer este contrato. A camada de use cases depende apenas desta
    abstração.
    """

    @abstractmethod
    def salvar(self, insumo: Insumo) -> None:
        """Persiste o insumo, inserindo-o ou atualizando-o pelo código de barras."""

    @abstractmethod
    def buscar_por_codigo_barras(self, codigo_barras: str) -> Optional[Insumo]:
        """Retorna o insumo com o código de barras informado ou None se não existir."""

    @abstractmethod
    def registrar_movimentacao(self, movimentacao: Movimentacao) -> None:
        """Persiste uma movimentação de estoque (entrada ou saída)."""

    @abstractmethod
    def listar_movimentacoes_por_codigo_barras(self, codigo_barras: str) -> List[Movimentacao]:
        """Retorna as movimentações do código de barras, da mais recente para a mais antiga, com o nome do responsável."""

    @abstractmethod
    def listar_todas_movimentacoes(self) -> List[Movimentacao]:
        """Retorna as movimentações de todos os insumos, da mais recente para a mais antiga, com o nome do responsável e do item."""

    @abstractmethod
    def listar_todos(self, busca: Optional[str] = None) -> List[Insumo]:
        """Retorna os insumos ordenados por código de barras. Se `busca` for informada, filtra por código de barras ou nome sem diferenciar maiúsculas."""

    @abstractmethod
    def deletar_por_codigo_barras(self, codigo_barras: str) -> None:
        """Remove o insumo com o código de barras informado e seu histórico de movimentações."""

    @abstractmethod
    def atualizar(self, insumo: Insumo) -> None:
        """Atualiza um insumo existente no repositório (upsert pelo código de barras)."""

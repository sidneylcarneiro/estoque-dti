"""Entidade de domínio Insumo (Bounded Context: Gestão de Insumos)."""
from dataclasses import dataclass, field
from typing import Optional

from .exceptions import EstoqueInsuficienteError


@dataclass
class Insumo:
    codigo_barras: str
    nome: str
    categoria: str
    estoque_minimo: int
    cadastrado_por_id: Optional[int] = None
    saldo: int = field(default=0, init=False)
    imagem_url: Optional[str] = None
    # Soft delete: itens inativos ficam ocultos do catálogo mas preservam o histórico.
    ativo: bool = field(default=True, init=False)

    def adicionar_quantidade(self, quantidade: int) -> None:
        if quantidade <= 0:
            raise ValueError("A quantidade a adicionar deve ser maior que zero.")
        self.saldo += quantidade

    def remover_quantidade(self, quantidade: int) -> None:
        if quantidade <= 0:
            raise ValueError("A quantidade a remover deve ser maior que zero.")
        if quantidade > self.saldo:
            raise EstoqueInsuficienteError(
                f"Saldo insuficiente: disponível {self.saldo}, solicitado {quantidade}."
            )
        self.saldo -= quantidade

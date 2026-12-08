"""Movimentação de estoque do Bounded Context Gestão de Insumos."""
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional


class TipoMovimentacao(str, Enum):
    ENTRADA = "ENTRADA"
    SAIDA = "SAIDA"


def _agora_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Movimentacao:
    codigo_barras: str
    tipo: TipoMovimentacao
    quantidade: int
    usuario_id: Optional[int] = None
    observacoes: Optional[str] = None
    # Dados fiscais da compra (opcionais; preenchidos apenas nas entradas por nota fiscal).
    data_recebimento: Optional[date] = None
    dados_nota: Optional[str] = None
    criado_em: Optional[datetime] = field(default_factory=_agora_utc)
    # Preenchido somente nas leituras de histórico (nome do responsável, vindo do JOIN com usuários).
    usuario_nome: Optional[str] = None
    # Preenchido somente no histórico geral (nome do item, vindo do JOIN com insumos).
    nome_item: Optional[str] = None


def normalizar_texto(observacoes: Optional[str]) -> Optional[str]:
    """Remove espaços das pontas e converte texto vazio ou ausente em None."""
    if observacoes is None:
        return None
    return observacoes.strip() or None

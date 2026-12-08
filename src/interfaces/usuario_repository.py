"""Contrato de repositório do Bounded Context Usuários e Acesso."""
from abc import ABC, abstractmethod
from typing import List, Optional

from src.domain.usuario import Usuario


class UsuarioRepositoryInterface(ABC):
    """Porta de persistência para a entidade Usuario.

    Os casos de uso dependem apenas desta abstração.
    """

    @abstractmethod
    def salvar(self, usuario: Usuario) -> Usuario:
        """Insere o usuário (atribuindo id) ou atualiza o existente pelo id. Retorna o usuário persistido."""

    @abstractmethod
    def buscar_por_username(self, username: str) -> Optional[Usuario]:
        """Retorna o usuário com o username informado ou None se não existir."""

    @abstractmethod
    def buscar_por_id(self, usuario_id: int) -> Optional[Usuario]:
        """Retorna o usuário com o id informado ou None se não existir."""

    @abstractmethod
    def listar_todos(self) -> List[Usuario]:
        """Retorna apenas os usuários ativos (ativo == True), ordenados por username."""

    @abstractmethod
    def atualizar(self, usuario: Usuario) -> Usuario:
        """Persiste as mudanças de um usuário existente (identificado pelo id). Retorna o usuário persistido."""

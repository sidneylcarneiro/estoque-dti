"""Entidade de domínio Usuario (Bounded Context: Usuários e Acesso).

A entidade nunca aceita senha em texto plano: o campo `senha_hash` precisa ter
o formato de um hash bcrypt. A geração do hash fica na camada de infraestrutura.
"""
import re
from dataclasses import dataclass
from typing import Optional

from .exceptions import PermissaoNegadaError

SENHA_PADRAO = "mudar@123"

# Administrador de emergência fixo e inalterável: não pode ser excluído nem
# rebaixado pela interface. Sua senha só pode ser resetada pelo script CLI.
USERNAME_ADMIN_EMERGENCIA = "admin"

# Lápide (tombstone) do soft delete: marcada no lugar do hash após a exclusão
# lógica. Nunca autentica (a verificação bcrypt a rejeita) e sinaliza o usuário
# como desativado ao ser recarregado da persistência.
SENHA_INATIVO = "INATIVO_DELETADO"

# Formato do hash bcrypt: $2a$/$2b$/$2y$, custo de 2 dígitos e 53 caracteres do alfabeto bcrypt.
_FORMATO_BCRYPT = re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}")


def _validar_hash_bcrypt(senha_hash: str) -> None:
    # A lápide do soft delete não é um hash bcrypt, mas é aceita como estado
    # terminal de usuário excluído. Ela nunca passa na verificação de login.
    if senha_hash == SENHA_INATIVO:
        return
    if not _FORMATO_BCRYPT.fullmatch(senha_hash or ""):
        raise ValueError(
            "senha_hash deve ser um hash bcrypt válido; senhas em texto plano não são aceitas."
        )


def _validar_obrigatorio(campo: str, valor: str) -> None:
    if not valor or not valor.strip():
        raise ValueError(f"O campo '{campo}' é obrigatório.")


@dataclass
class Usuario:
    username: str
    nome_completo: str
    senha_hash: str
    is_admin: bool = False
    precisa_trocar_senha: bool = True
    ativo: bool = True
    id: Optional[int] = None

    def __post_init__(self) -> None:
        _validar_obrigatorio("username", self.username)
        _validar_obrigatorio("nome_completo", self.nome_completo)
        _validar_hash_bcrypt(self.senha_hash)

    def garantir_admin(self) -> None:
        if not self.is_admin:
            raise PermissaoNegadaError("Apenas administradores podem realizar esta operação.")

    def alterar_nome_completo(self, novo_nome: str) -> None:
        """Valida antes de alterar: nome vazio ou só com espaços é recusado sem mudar o estado."""
        _validar_obrigatorio("nome_completo", novo_nome)
        self.nome_completo = novo_nome.strip()

    def alterar_senha_hash(self, novo_hash: str) -> None:
        """Troca voluntária da senha pelo próprio usuário: libera o acesso normal."""
        _validar_hash_bcrypt(novo_hash)
        self.senha_hash = novo_hash
        self.precisa_trocar_senha = False

    def redefinir_senha_hash(self, novo_hash: str) -> None:
        """Redefinição administrativa: exige nova troca de senha no próximo login."""
        _validar_hash_bcrypt(novo_hash)
        self.senha_hash = novo_hash
        self.precisa_trocar_senha = True

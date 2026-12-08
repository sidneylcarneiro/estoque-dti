"""Utilitários de segurança: hash e verificação de senhas com bcrypt (via passlib).

Funções puras e isoladas, sem estado de domínio. O bcrypt aceita no máximo
72 bytes; senhas maiores são recusadas explicitamente em vez de truncadas.
"""
from passlib.context import CryptContext

LIMITE_BYTES_BCRYPT = 72

_contexto = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _excede_limite(senha: str) -> bool:
    return len(senha.encode("utf-8")) > LIMITE_BYTES_BCRYPT


def gerar_hash_senha(senha: str) -> str:
    if not senha:
        raise ValueError("A senha não pode ser vazia.")
    if _excede_limite(senha):
        raise ValueError(f"A senha não pode ultrapassar {LIMITE_BYTES_BCRYPT} bytes (limite do bcrypt).")
    return _contexto.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    if not senha or _excede_limite(senha):
        return False
    try:
        return _contexto.verify(senha, senha_hash)
    except ValueError:
        # Hash malformado não pode autenticar ninguém.
        return False

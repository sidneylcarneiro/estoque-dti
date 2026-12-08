"""Script de linha de comando para reset de senha (break-glass).

Redefine a senha de um usuário existente para a senha padrão e exige
troca no próximo login. Útil quando todos os administradores perderam o acesso.

Uso (com DATABASE_URL definida):
    python -m src.infrastructure.resetar_senha_cli --username joao
"""
import argparse
import os
import sys
from typing import Optional, Sequence

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.domain.exceptions import UsuarioNaoEncontradoError
from src.domain.usuario import SENHA_PADRAO, Usuario
from src.infrastructure.postgres_repository import (
    PostgresUsuarioRepository,
    criar_schema,
)
from src.infrastructure.security import gerar_hash_senha
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


def resetar_senha(repositorio: UsuarioRepositoryInterface, username: str) -> Usuario:
    """Redefine a senha do usuário para a padrão e marca troca obrigatória."""
    usuario = repositorio.buscar_por_username(username)
    if usuario is None:
        raise UsuarioNaoEncontradoError(f"Usuário '{username}' não encontrado.")
    usuario.redefinir_senha_hash(gerar_hash_senha(SENHA_PADRAO))
    return repositorio.salvar(usuario)


def main(argumentos: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reseta a senha de um usuário para o padrão de recuperação."
    )
    parser.add_argument("--username", required=True)
    args = parser.parse_args(argumentos)

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("Defina a variável de ambiente DATABASE_URL.", file=sys.stderr)
        return 1

    engine = create_engine(database_url, pool_pre_ping=True)
    criar_schema(engine)
    repositorio = PostgresUsuarioRepository(sessionmaker(bind=engine))

    try:
        try:
            atualizado = resetar_senha(repositorio, args.username)
        except UsuarioNaoEncontradoError as erro:
            print(f"Erro: {erro}", file=sys.stderr)
            return 1
    finally:
        engine.dispose()

    print(
        f"Senha do usuário '{atualizado.username}' resetada para '{SENHA_PADRAO}'. "
        "Troca de senha obrigatória no próximo login."
    )
    return 0


if __name__ == "__main__":  # pragma: no cover - ponto de entrada da linha de comando
    sys.exit(main())
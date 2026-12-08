"""Cria o primeiro usuário administrador direto no banco (linha de comando).

Uso (com DATABASE_URL definida):
    python -m src.infrastructure.criar_admin --username admin --nome "Administrador"

A senha inicial é a padrão (mudar@123) e o admin deve trocá-la no primeiro login.
Recusa criar se o username já existir.
"""
import argparse
import os
import sys
from typing import Optional, Sequence

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.domain.exceptions import UsuarioJaExisteError
from src.domain.usuario import SENHA_PADRAO, Usuario
from src.infrastructure.postgres_repository import PostgresUsuarioRepository, criar_schema
from src.infrastructure.security import gerar_hash_senha
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


def criar_admin(repositorio: UsuarioRepositoryInterface, username: str, nome: str) -> Usuario:
    """Cria o primeiro administrador.

    Não passa por CadastrarUsuario, que exige um admin já logado. Este script é o
    único caminho para criar o primeiro admin, por isso monta a entidade diretamente.
    """
    if repositorio.buscar_por_username(username) is not None:
        raise UsuarioJaExisteError(f"Já existe um usuário com username '{username}'.")

    admin = Usuario(
        username=username,
        nome_completo=nome,
        senha_hash=gerar_hash_senha(SENHA_PADRAO),
        is_admin=True,
        precisa_trocar_senha=True,
    )
    return repositorio.salvar(admin)


def main(argumentos: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Cria o primeiro administrador do sistema.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--nome", required=True)
    args = parser.parse_args(argumentos)

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("Defina a variável de ambiente DATABASE_URL.", file=sys.stderr)
        return 1

    engine = create_engine(database_url, pool_pre_ping=True)
    criar_schema(engine)
    repositorio = PostgresUsuarioRepository(sessionmaker(bind=engine))

    try:
        criado = criar_admin(repositorio, args.username, args.nome)
    except (UsuarioJaExisteError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    print(f"Administrador '{criado.username}' criado. Troca de senha obrigatória no primeiro login.")
    return 0


if __name__ == "__main__":  # pragma: no cover - ponto de entrada da linha de comando
    sys.exit(main())

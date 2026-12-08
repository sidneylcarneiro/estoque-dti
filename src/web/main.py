"""Ponto de entrada da aplicação: monta as dependências a partir do ambiente.

- DATABASE_URL definida: PostgreSQL para insumos e usuários.
- Sem DATABASE_URL: repositórios em memória (desenvolvimento).
- JWT_SECRET_KEY: obrigatória para assinar os tokens de acesso.
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.infrastructure.in_memory_repository import FakeInsumoRepository, FakeUsuarioRepository
from src.infrastructure.postgres_repository import (
    PostgresInsumoRepository,
    PostgresUsuarioRepository,
    criar_schema,
)
from src.web.aplicacao import create_app


def _carregar_repositorios():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return FakeInsumoRepository(), FakeUsuarioRepository()

    engine = create_engine(database_url, pool_pre_ping=True)
    criar_schema(engine)
    fabrica = sessionmaker(bind=engine)
    return PostgresInsumoRepository(fabrica), PostgresUsuarioRepository(fabrica)


def _carregar_chave_jwt() -> str:
    chave = os.getenv("JWT_SECRET_KEY")
    if not chave:
        raise RuntimeError("Defina a variável de ambiente JWT_SECRET_KEY.")
    return chave


insumos, usuarios = _carregar_repositorios()
app = create_app(insumos, usuarios, _carregar_chave_jwt())

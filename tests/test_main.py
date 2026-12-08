"""Testes da composição de ambiente em main.py: escolha de repositórios e chave JWT."""
import importlib

import pytest

from src.infrastructure.in_memory_repository import FakeInsumoRepository, FakeUsuarioRepository
from src.infrastructure.postgres_repository import PostgresInsumoRepository, PostgresUsuarioRepository


def _carregar_main(monkeypatch, **ambiente):
    for nome in ("DATABASE_URL", "JWT_SECRET_KEY"):
        monkeypatch.delenv(nome, raising=False)
    for nome, valor in ambiente.items():
        monkeypatch.setenv(nome, valor)
    import src.web.main as main

    return importlib.reload(main)


def test_sem_database_url_usa_repositorios_em_memoria(monkeypatch):
    main = _carregar_main(monkeypatch, JWT_SECRET_KEY="chave-de-teste-com-tamanho-suficiente-123")

    assert isinstance(main.insumos, FakeInsumoRepository)
    assert isinstance(main.usuarios, FakeUsuarioRepository)


def test_com_database_url_usa_repositorios_postgres(monkeypatch, tmp_path):
    url = f"sqlite:///{tmp_path / 'main.db'}"
    main = _carregar_main(
        monkeypatch,
        DATABASE_URL=url,
        JWT_SECRET_KEY="chave-de-teste-com-tamanho-suficiente-123",
    )

    assert isinstance(main.insumos, PostgresInsumoRepository)
    assert isinstance(main.usuarios, PostgresUsuarioRepository)


def test_sem_jwt_secret_key_levanta_erro_claro(monkeypatch):
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        _carregar_main(monkeypatch)

"""Testes do script de linha de comando para reset de senha (break-glass)."""
import pytest

from src.domain.exceptions import UsuarioNaoEncontradoError
from src.domain.usuario import SENHA_PADRAO
from src.infrastructure.resetar_senha_cli import resetar_senha, main
from src.infrastructure.in_memory_repository import FakeUsuarioRepository
from src.infrastructure.security import verificar_senha
from tests.conftest import SENHA, hash_senha as _hash_senha  # noqa: F401  (fixture)


def _criar_usuario_com_senha(repo, username: str, senha: str = "senha-qualquer"):
    from src.domain.usuario import Usuario
    from src.infrastructure.security import gerar_hash_senha

    usuario = Usuario(
        username=username,
        nome_completo="Usuário Teste",
        senha_hash=gerar_hash_senha(senha),
        is_admin=False,
        precisa_trocar_senha=False,
    )
    return repo.salvar(usuario)


# ---------- Testes da função resetar_senha (repositório injetável) ----------


def test_resetar_senha_cli_reseta_senha_e_marca_troca_obrigatoria():
    repo = FakeUsuarioRepository()
    _criar_usuario_com_senha(repo, "joao")

    atualizado = resetar_senha(repo, "joao")

    persistido = repo.buscar_por_username("joao")
    assert persistido == atualizado
    assert persistido.precisa_trocar_senha is True
    assert verificar_senha(SENHA_PADRAO, persistido.senha_hash)


def test_resetar_senha_cli_usuario_nao_encontrado_levanta_erro():
    repo = FakeUsuarioRepository()

    with pytest.raises(UsuarioNaoEncontradoError):
        resetar_senha(repo, "nao-existe")


# ---------- Testes da função main (integração com banco real via env) ----------


def test_main_sem_database_url_falha_com_codigo_1(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    codigo = main(["--username", "joao"])

    assert codigo == 1
    assert "DATABASE_URL" in capsys.readouterr().err


def test_main_reset_senha_sucesso(monkeypatch, capsys, tmp_path):
    url = f"sqlite:///{tmp_path / 'reset.db'}"
    monkeypatch.setenv("DATABASE_URL", url)

    # Cria o usuário primeiro
    from src.domain.usuario import Usuario
    from src.infrastructure.security import gerar_hash_senha
    from src.infrastructure.postgres_repository import (
        PostgresUsuarioRepository,
        criar_schema,
    )
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(url, pool_pre_ping=True)
    criar_schema(engine)
    repo = PostgresUsuarioRepository(sessionmaker(bind=engine))
    repo.salvar(
        Usuario(
            username="joao",
            nome_completo="João Silva",
            senha_hash=gerar_hash_senha("senha-antiga"),
            is_admin=False,
            precisa_trocar_senha=False,
        )
    )
    engine.dispose()

    codigo = main(["--username", "joao"])

    assert codigo == 0
    saida = capsys.readouterr().out
    assert "resetada" in saida
    assert SENHA_PADRAO in saida

    # Verifica que a senha foi realmente alterada no banco
    engine = create_engine(url, pool_pre_ping=True)
    repo2 = PostgresUsuarioRepository(sessionmaker(bind=engine))
    usuario = repo2.buscar_por_username("joao")
    assert verificar_senha(SENHA_PADRAO, usuario.senha_hash)
    assert usuario.precisa_trocar_senha is True
    engine.dispose()


def test_main_usuario_nao_encontrado_falha_com_codigo_1(monkeypatch, capsys, tmp_path):
    url = f"sqlite:///{tmp_path / 'nao-encontrado.db'}"
    monkeypatch.setenv("DATABASE_URL", url)

    codigo = main(["--username", "inexistente"])

    assert codigo == 1
    assert "não encontrado" in capsys.readouterr().err
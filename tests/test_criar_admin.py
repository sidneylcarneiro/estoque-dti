"""Testes do script de criação do primeiro administrador."""
import pytest

from src.domain.exceptions import UsuarioJaExisteError
from src.domain.usuario import SENHA_PADRAO
from src.infrastructure.criar_admin import criar_admin, main
from src.infrastructure.in_memory_repository import FakeUsuarioRepository
from src.infrastructure.security import verificar_senha


def test_criar_admin_persiste_administrador_com_troca_obrigatoria():
    repo = FakeUsuarioRepository()

    admin = criar_admin(repo, "admin", "Administrador")

    persistido = repo.buscar_por_username("admin")
    assert persistido == admin
    assert persistido.is_admin is True
    assert persistido.precisa_trocar_senha is True
    assert verificar_senha(SENHA_PADRAO, persistido.senha_hash)


def test_criar_admin_com_username_existente_levanta_erro():
    repo = FakeUsuarioRepository()
    criar_admin(repo, "admin", "Administrador")

    with pytest.raises(UsuarioJaExisteError):
        criar_admin(repo, "admin", "Outro")


def test_main_sem_database_url_falha_com_codigo_1(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    codigo = main(["--username", "admin", "--nome", "Admin"])

    assert codigo == 1
    assert "DATABASE_URL" in capsys.readouterr().err


def test_main_com_username_existente_falha_com_codigo_1(monkeypatch, capsys, tmp_path):
    url = f"sqlite:///{tmp_path / 'teste.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    assert main(["--username", "admin", "--nome", "Admin"]) == 0

    codigo = main(["--username", "admin", "--nome", "Outro"])

    assert codigo == 1
    assert "Erro:" in capsys.readouterr().err


def test_main_com_username_vazio_falha_com_codigo_1(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'vazio.db'}")

    codigo = main(["--username", "   ", "--nome", "Admin"])

    assert codigo == 1
    assert "Erro:" in capsys.readouterr().err


def test_main_cria_admin_no_banco(monkeypatch, capsys, tmp_path):
    url = f"sqlite:///{tmp_path / 'novo.db'}"
    monkeypatch.setenv("DATABASE_URL", url)

    codigo = main(["--username", "admin", "--nome", "Administrador"])

    assert codigo == 0
    assert "criado" in capsys.readouterr().out

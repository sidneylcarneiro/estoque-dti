"""Testes dos repositórios de Usuario: contrato comum para o fake e para o adaptador PostgreSQL.

O adaptador PostgreSQL usa SQLite em memória com a mesma camada ORM, como nos demais testes.
"""
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.domain.usuario import Usuario
from src.infrastructure.in_memory_repository import FakeUsuarioRepository
from src.infrastructure.postgres_repository import PostgresUsuarioRepository, criar_schema

HASH_VALIDO = "$2b$12$" + "a" * 53
HASH_VALIDO_OUTRO = "$2b$12$" + "b" * 53


@pytest.fixture
def repo_postgres():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    criar_schema(engine)
    yield PostgresUsuarioRepository(sessionmaker(bind=engine))
    engine.dispose()


@pytest.fixture(params=["fake", "postgres"])
def repositorio(request):
    if request.param == "fake":
        return FakeUsuarioRepository()
    return request.getfixturevalue("repo_postgres")


def _usuario(username: str = "joao", is_admin: bool = False) -> Usuario:
    return Usuario(
        username=username,
        nome_completo="João Silva",
        senha_hash=HASH_VALIDO,
        is_admin=is_admin,
    )


# ---------- contrato comum ----------


def test_salvar_usuario_novo_atribui_id(repositorio):
    usuario = _usuario()

    salvo = repositorio.salvar(usuario)

    assert salvo.id is not None
    assert salvo.id == usuario.id


def test_buscar_por_username_devolve_usuario_salvo(repositorio):
    salvo = repositorio.salvar(_usuario(is_admin=True))

    encontrado = repositorio.buscar_por_username("joao")

    assert encontrado == salvo
    assert encontrado.nome_completo == "João Silva"
    assert encontrado.senha_hash == HASH_VALIDO
    assert encontrado.is_admin is True
    assert encontrado.precisa_trocar_senha is True


def test_buscar_por_username_inexistente_retorna_none(repositorio):
    assert repositorio.buscar_por_username("ninguem") is None


def test_buscar_por_id_devolve_usuario_salvo(repositorio):
    salvo = repositorio.salvar(_usuario())

    assert repositorio.buscar_por_id(salvo.id) == salvo


def test_buscar_por_id_inexistente_retorna_none(repositorio):
    assert repositorio.buscar_por_id(999) is None


def test_salvar_usuario_existente_atualiza_senha_e_flag_sem_duplicar(repositorio):
    salvo = repositorio.salvar(_usuario())
    salvo.alterar_senha_hash(HASH_VALIDO_OUTRO)

    repositorio.salvar(salvo)

    atualizado = repositorio.buscar_por_id(salvo.id)
    assert atualizado.senha_hash == HASH_VALIDO_OUTRO
    assert atualizado.precisa_trocar_senha is False
    assert atualizado.id == salvo.id


def test_listar_todos_devolve_usuarios_ordenados_por_username(repositorio):
    repositorio.salvar(_usuario(username="maria"))
    repositorio.salvar(_usuario(username="joao"))

    assert [u.username for u in repositorio.listar_todos()] == ["joao", "maria"]


def test_atualizar_persiste_mudancas_do_usuario(repositorio):
    salvo = repositorio.salvar(_usuario(username="joao"))
    salvo.username = "joao_20012025"
    salvo.ativo = False
    salvo.senha_hash = "INATIVO_DELETADO"

    atualizado = repositorio.atualizar(salvo)

    assert atualizado == salvo
    persistido = repositorio.buscar_por_id(salvo.id)
    assert persistido.username == "joao_20012025"
    assert persistido.ativo is False
    assert persistido.senha_hash == "INATIVO_DELETADO"
    # O username original ficou livre para um novo cadastro.
    assert repositorio.buscar_por_username("joao") is None


def test_listar_todos_filtra_apenas_usuarios_ativos(repositorio):
    repositorio.salvar(_usuario(username="joao"))
    inativo = _usuario(username="maria")
    inativo.ativo = False
    repositorio.salvar(inativo)

    assert [u.username for u in repositorio.listar_todos()] == ["joao"]


# ---------- específico do PostgreSQL ----------


def test_criar_schema_cria_tabela_usuarios(repo_postgres):
    engine = repo_postgres._session_factory.kw["bind"]

    assert inspect(engine).has_table("usuarios")


def test_username_duplicado_e_recusado_pelo_banco(repo_postgres):
    repo_postgres.salvar(_usuario(username="joao"))

    with pytest.raises(IntegrityError):
        repo_postgres.salvar(_usuario(username="joao"))

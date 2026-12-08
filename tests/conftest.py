"""Fixtures compartilhadas: aplicação com repositórios em memória e cliente HTTP de teste."""
import pytest
from fastapi.testclient import TestClient

from src.domain.usuario import Usuario
from src.infrastructure.in_memory_repository import FakeInsumoRepository, FakeUsuarioRepository
from src.infrastructure.security import gerar_hash_senha
from src.web.aplicacao import create_app

CHAVE_JWT = "chave-de-teste-com-tamanho-suficiente-123"
SENHA = "senha-de-teste-123"


@pytest.fixture(scope="session")
def hash_senha() -> str:
    # bcrypt real é lento; o hash é calculado uma vez por sessão de testes.
    return gerar_hash_senha(SENHA)


@pytest.fixture
def usuarios(hash_senha) -> FakeUsuarioRepository:
    repo = FakeUsuarioRepository()
    repo.salvar(
        Usuario(
            username="joao",
            nome_completo="João Silva",
            senha_hash=hash_senha,
            precisa_trocar_senha=False,
        )
    )
    repo.salvar(
        Usuario(
            username="novato",
            nome_completo="Novato Souza",
            senha_hash=hash_senha,
            precisa_trocar_senha=True,
        )
    )
    return repo


@pytest.fixture
def insumos() -> FakeInsumoRepository:
    return FakeInsumoRepository()


@pytest.fixture
def cliente(insumos, usuarios) -> TestClient:
    # follow_redirects=False para os testes conferirem o status e o header Location.
    return TestClient(create_app(insumos, usuarios, CHAVE_JWT), follow_redirects=False)


@pytest.fixture
def logar(cliente):
    def _logar(username: str = "joao") -> None:
        resposta = cliente.post("/login", data={"username": username, "password": SENHA})
        assert resposta.status_code == 303

    return _logar

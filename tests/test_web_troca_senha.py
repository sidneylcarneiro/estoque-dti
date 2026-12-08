"""Testes HTTP da troca de senha pendente e da rota de alteração de senha do próprio usuário."""
from tests.conftest import SENHA


def test_usuario_com_troca_pendente_e_redirecionado_para_alterar_senha(cliente, logar):
    logar("novato")

    resposta = cliente.get("/", headers={"Accept": "text/html"})

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/usuarios/alterar-senha"


def test_api_com_troca_pendente_retorna_403(cliente, logar):
    logar("novato")

    resposta = cliente.get("/insumos")

    assert resposta.status_code == 403
    assert "trocar a senha" in resposta.json()["detail"]


def test_troca_pendente_via_htmx_usa_hx_redirect(cliente, logar):
    logar("novato")

    resposta = cliente.get("/", headers={"HX-Request": "true"})

    assert resposta.status_code == 200
    assert resposta.headers["HX-Redirect"] == "/usuarios/alterar-senha"


def test_tela_alterar_senha_exige_login(cliente):
    assert cliente.get("/usuarios/alterar-senha").status_code == 401


def test_tela_alterar_senha_renderiza_formulario(cliente, logar):
    logar("novato")

    resposta = cliente.get("/usuarios/alterar-senha")

    assert resposta.status_code == 200
    assert 'name="nova_senha"' in resposta.text
    assert 'name="nova_senha_confirmacao"' in resposta.text


def test_alterar_senha_com_senha_atual_correta_libera_acesso_e_guarda_hash(
    cliente, logar, usuarios
):
    logar("novato")

    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": SENHA,
            "nova_senha": "nova-senha-123",
            "nova_senha_confirmacao": "nova-senha-123",
        },
    )

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/"
    assert cliente.get("/insumos").status_code == 200
    persistido = usuarios.buscar_por_username("novato")
    assert persistido.precisa_trocar_senha is False
    assert "nova-senha-123" not in persistido.senha_hash


def test_alterar_senha_com_senha_atual_incorreta_retorna_400_sem_alterar(
    cliente, logar, usuarios
):
    logar("novato")

    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": "errada",
            "nova_senha": "nova-senha-123",
            "nova_senha_confirmacao": "nova-senha-123",
        },
    )

    assert resposta.status_code == 400
    assert "A senha atual informada está incorreta." in resposta.text
    assert usuarios.buscar_por_username("novato").precisa_trocar_senha is True


def test_alterar_senha_vazia_retorna_422(cliente, logar):
    logar("novato")

    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": SENHA,
            "nova_senha": "",
            "nova_senha_confirmacao": "",
        },
    )

    assert resposta.status_code == 422
    assert "A senha não pode ser vazia." in resposta.text


def test_alterar_senha_sem_login_retorna_401(cliente):
    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": SENHA,
            "nova_senha": "nova-senha-123",
            "nova_senha_confirmacao": "nova-senha-123",
        },
    )

    assert resposta.status_code == 401


def test_alterar_senha_via_htmx_libera_acesso_com_hx_redirect(cliente, logar, usuarios):
    logar("novato")

    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": SENHA,
            "nova_senha": "nova-senha-123",
            "nova_senha_confirmacao": "nova-senha-123",
        },
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 200
    assert resposta.headers["HX-Redirect"] == "/"
    assert usuarios.buscar_por_username("novato").precisa_trocar_senha is False


def test_alterar_senha_com_senha_atual_incorreta_via_htmx_retorna_400(cliente, logar):
    logar("novato")

    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": "errada",
            "nova_senha": "nova-senha-123",
            "nova_senha_confirmacao": "nova-senha-123",
        },
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 400
    assert "A senha atual informada está incorreta." in resposta.text


def test_alterar_senha_com_confirmacao_diferente_retorna_422_sem_alterar(
    cliente, logar, usuarios
):
    logar("novato")

    resposta = cliente.post(
        "/usuarios/alterar-senha",
        data={
            "senha_atual": SENHA,
            "nova_senha": "nova-senha-123",
            "nova_senha_confirmacao": "outra-senha-456",
        },
    )

    assert resposta.status_code == 422
    assert "As senhas não coincidem." in resposta.text
    assert usuarios.buscar_por_username("novato").precisa_trocar_senha is True

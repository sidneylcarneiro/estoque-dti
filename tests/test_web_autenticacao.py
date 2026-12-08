"""Testes HTTP de login, logout e proteção das rotas por cookie."""
from src.domain.usuario import Usuario
from src.web.dependencias import criar_token
from tests.conftest import CHAVE_JWT, SENHA


def test_get_login_renderiza_formulario(cliente):
    resposta = cliente.get("/login")

    assert resposta.status_code == 200
    assert 'name="username"' in resposta.text
    assert 'name="password"' in resposta.text


def test_login_valido_define_cookie_httponly_e_redireciona_para_home(cliente):
    resposta = cliente.post("/login", data={"username": "joao", "password": SENHA})

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/"
    cabecalho = resposta.headers["set-cookie"]
    assert cabecalho.startswith("access_token=")
    assert "httponly" in cabecalho.lower()


def test_login_htmx_responde_com_hx_redirect_para_home(cliente):
    resposta = cliente.post(
        "/login",
        data={"username": "joao", "password": SENHA},
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 200
    assert resposta.headers["HX-Redirect"] == "/"
    assert "access_token=" in resposta.headers["set-cookie"]


def test_login_com_senha_errada_retorna_401_sem_cookie(cliente):
    resposta = cliente.post("/login", data={"username": "joao", "password": "errada"})

    assert resposta.status_code == 401
    assert "set-cookie" not in resposta.headers
    assert "Usuário ou senha inválidos." in resposta.text


def test_login_de_usuario_inexistente_retorna_401(cliente):
    resposta = cliente.post("/login", data={"username": "ninguem", "password": SENHA})

    assert resposta.status_code == 401
    assert "set-cookie" not in resposta.headers


def test_logout_remove_cookie_e_redireciona_para_login(cliente, logar):
    logar()

    resposta = cliente.get("/logout")

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/login"
    assert "max-age=0" in resposta.headers["set-cookie"].lower()


def test_logout_via_htmx_usa_hx_redirect_e_remove_cookie(cliente, logar):
    logar()

    resposta = cliente.get("/logout", headers={"HX-Request": "true"})

    assert resposta.status_code == 200
    assert resposta.headers["HX-Redirect"] == "/login"
    assert "max-age=0" in resposta.headers["set-cookie"].lower()


def test_rota_protegida_sem_cookie_retorna_401_json(cliente):
    resposta = cliente.get("/insumos")

    assert resposta.status_code == 401
    assert resposta.json()["detail"] == "Não autenticado."


def test_cookie_com_token_invalido_retorna_401(cliente):
    cliente.cookies.set("access_token", "token.invalido")

    assert cliente.get("/insumos").status_code == 401


def test_token_de_usuario_inexistente_retorna_401(cliente, hash_senha):
    fantasma = Usuario(id=999, username="fantasma", nome_completo="Fantasma", senha_hash=hash_senha)
    cliente.cookies.set("access_token", criar_token(fantasma, CHAVE_JWT))

    assert cliente.get("/insumos").status_code == 401


def test_pagina_sem_login_redireciona_para_login(cliente):
    resposta = cliente.get("/", headers={"Accept": "text/html"})

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/login"


def test_pagina_sem_login_via_htmx_usa_hx_redirect(cliente):
    resposta = cliente.get("/", headers={"HX-Request": "true"})

    assert resposta.status_code == 200
    assert resposta.headers["HX-Redirect"] == "/login"


def test_login_htmx_com_senha_errada_responde_alerta_200_sem_cookie(cliente):
    resposta = cliente.post(
        "/login",
        data={"username": "joao", "password": "errada"},
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 200
    assert "set-cookie" not in resposta.headers
    assert "HX-Redirect" not in resposta.headers
    assert "Usuário ou senha inválidos." in resposta.text
    assert "alert-danger" in resposta.text


"""Testes HTTP da página "Meu Perfil": visualizar e editar o próprio nome completo."""


def test_get_perfil_exige_login(cliente):
    assert cliente.get("/perfil").status_code == 401


def test_get_perfil_renderiza_dados_do_usuario_logado(cliente, logar):
    logar("joao")

    resposta = cliente.get("/perfil")

    assert resposta.status_code == 200
    assert "<html" in resposta.text
    assert 'value="joao"' in resposta.text
    assert "readonly" in resposta.text
    assert 'name="nome_completo"' in resposta.text
    assert 'value="João Silva"' in resposta.text
    assert 'hx-post="/perfil"' in resposta.text
    assert 'hx-target="#alertas-perfil"' in resposta.text
    assert 'hx-swap="innerHTML"' in resposta.text
    assert 'href="/usuarios/alterar-senha"' in resposta.text


def test_get_perfil_com_troca_de_senha_pendente_redireciona(cliente, logar):
    logar("novato")

    resposta = cliente.get("/perfil", headers={"Accept": "text/html"})

    assert resposta.status_code == 303
    assert resposta.headers["location"] == "/usuarios/alterar-senha"


def test_dropdown_do_usuario_tem_link_meu_perfil(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'href="/perfil"' in texto
    assert "Meu Perfil" in texto


def test_post_perfil_atualiza_nome_e_retorna_alerta_de_sucesso_sem_pagina_completa(
    cliente, logar, usuarios
):
    logar("joao")

    resposta = cliente.post(
        "/perfil",
        data={"nome_completo": "João P. Silva"},
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 200
    assert '<div class="alert alert-success"' in resposta.text
    assert "Perfil atualizado!" in resposta.text
    assert "<html" not in resposta.text
    assert usuarios.buscar_por_username("joao").nome_completo == "João P. Silva"


def test_post_perfil_sem_login_retorna_401(cliente):
    resposta = cliente.post("/perfil", data={"nome_completo": "Qualquer"})

    assert resposta.status_code == 401


def test_post_perfil_com_nome_vazio_retorna_422_sem_alterar(cliente, logar, usuarios):
    logar("joao")

    resposta = cliente.post(
        "/perfil",
        data={"nome_completo": "   "},
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 422
    assert "O campo &#39;nome_completo&#39; é obrigatório." in resposta.text
    assert usuarios.buscar_por_username("joao").nome_completo == "João Silva"


def test_post_perfil_com_troca_de_senha_pendente_via_htmx_redireciona(cliente, logar, usuarios):
    logar("novato")

    resposta = cliente.post(
        "/perfil",
        data={"nome_completo": "Novo Nome"},
        headers={"HX-Request": "true"},
    )

    assert resposta.status_code == 200
    assert resposta.headers["HX-Redirect"] == "/usuarios/alterar-senha"
    assert usuarios.buscar_por_username("novato").nome_completo == "Novato Souza"

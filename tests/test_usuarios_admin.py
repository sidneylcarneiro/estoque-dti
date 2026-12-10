"""Testes do painel administrativo de usuários: listagem, cadastro e reset de senha por HTTP."""
from src.domain.usuario import SENHA_PADRAO
from src.infrastructure.security import verificar_senha
from tests.conftest import SENHA


def test_listar_usuarios_do_repositorio_fake(usuarios):
    nomes = sorted(u.username for u in usuarios.listar_todos())

    assert nomes == ["joao", "novato"]


def test_tela_usuarios_exige_login(cliente):
    assert cliente.get("/usuarios").status_code == 401


def test_tela_usuarios_bloqueada_para_comum(cliente, logar):
    logar("joao")

    resposta = cliente.get("/usuarios")

    assert resposta.status_code == 403


def test_tela_usuarios_lista_usuarios_para_admin(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.get("/usuarios")

    assert resposta.status_code == 200
    assert "joao" in resposta.text
    assert "novato" in resposta.text


def test_admin_cadastra_usuario_com_senha_padrao(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.post("/usuarios", data={"username": "maria", "nome_completo": "Maria Lima", "is_admin": "false"})

    assert resposta.status_code == 200
    criado = usuarios.buscar_por_username("maria")
    assert criado is not None
    assert criado.is_admin is False
    assert criado.precisa_trocar_senha is True
    assert verificar_senha(SENHA_PADRAO, criado.senha_hash)


def test_admin_cadastra_administrador_com_flag_is_admin(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.post("/usuarios", data={"username": "maria", "nome_completo": "Maria Lima", "is_admin": "true"})

    assert resposta.status_code == 200
    assert usuarios.buscar_por_username("maria").is_admin is True


def test_cadastro_de_usuario_duplicado_retorna_409(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.post("/usuarios", data={"username": "joao", "nome_completo": "Outro", "is_admin": "false"})

    assert resposta.status_code == 409
    assert "já existe" in resposta.text.lower()


def test_admin_reseta_senha_de_usuario_para_padrao(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.post("/usuarios/joao/reset")

    assert resposta.status_code == 200
    assert f"Senha resetada para {SENHA_PADRAO}" in resposta.text
    alvo = usuarios.buscar_por_username("joao")
    assert alvo.precisa_trocar_senha is True
    assert verificar_senha(SENHA_PADRAO, alvo.senha_hash)


def test_reset_de_usuario_inexistente_retorna_404(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    assert cliente.post("/usuarios/ninguem/reset").status_code == 404


def test_reset_por_usuario_comum_retorna_403(cliente, logar):
    logar("joao")

    assert cliente.post("/usuarios/novato/reset").status_code == 403



def test_cadastro_com_username_vazio_retorna_422_sem_gravar(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")
    quantidade_antes = len(usuarios.listar_todos())

    resposta = cliente.post("/usuarios", data={"username": "   ", "nome_completo": "Sem Nome", "is_admin": "false"})

    assert resposta.status_code == 422
    assert "O campo &#39;username&#39; é obrigatório." in resposta.text
    assert len(usuarios.listar_todos()) == quantidade_antes


def test_admin_exclui_usuario_comum(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.delete("/usuarios/novato")

    assert resposta.status_code == 200
    assert usuarios.buscar_por_username("novato") is None
    assert "novato" not in resposta.text


def test_exclusao_do_administrador_de_emergencia_retorna_403(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.delete("/usuarios/admin")

    assert resposta.status_code == 403
    assert "não pode ser excluído" in resposta.json()["detail"]
    assert usuarios.buscar_por_username("admin") is not None


def test_exclusao_de_usuario_inexistente_retorna_404(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.delete("/usuarios/ninguem")

    assert resposta.status_code == 404
    assert "não encontrado" in resposta.text.lower()


def test_exclusao_por_usuario_comum_retorna_403(cliente, logar):
    logar("joao")

    assert cliente.delete("/usuarios/novato").status_code == 403


def test_reset_de_senha_do_administrador_de_emergencia_retorna_403(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(Usuario(username="admin", nome_completo="Admin", senha_hash=hash_senha, is_admin=True, precisa_trocar_senha=False))
    logar("admin")

    resposta = cliente.post("/usuarios/admin/reset")

    assert resposta.status_code == 403
    assert "script CLI" in resposta.json()["detail"]


# ---------- HX-Trigger (SweetAlert2) ----------


def test_cadastro_de_usuario_envia_hx_trigger_popup_com_limpeza_do_form(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(
        Usuario(
            username="admin",
            nome_completo="Admin",
            senha_hash=hash_senha,
            is_admin=True,
            precisa_trocar_senha=False,
        )
    )
    logar("admin")

    resposta = cliente.post(
        "/usuarios", data={"username": "maria", "nome_completo": "Maria Lima", "is_admin": "false"}
    )

    trigger = resposta.headers["HX-Trigger"]
    assert "mostrarAlerta" in trigger
    assert "success" in trigger
    assert "form-novo-usuario" in trigger


def test_reset_de_senha_envia_hx_trigger_popup(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(
        Usuario(
            username="admin",
            nome_completo="Admin",
            senha_hash=hash_senha,
            is_admin=True,
            precisa_trocar_senha=False,
        )
    )
    logar("admin")

    resposta = cliente.post("/usuarios/joao/reset")

    trigger = resposta.headers["HX-Trigger"]
    assert "mostrarAlerta" in trigger
    assert "success" in trigger
    assert "mudar@123" in trigger


def test_exclusao_de_usuario_envia_hx_trigger_popup(cliente, logar, usuarios, hash_senha):
    from src.domain.usuario import Usuario

    usuarios.salvar(
        Usuario(
            username="admin",
            nome_completo="Admin",
            senha_hash=hash_senha,
            is_admin=True,
            precisa_trocar_senha=False,
        )
    )
    logar("admin")

    resposta = cliente.delete("/usuarios/novato")

    trigger = resposta.headers["HX-Trigger"]
    assert "mostrarAlerta" in trigger
    assert "success" in trigger



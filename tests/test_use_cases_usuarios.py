"""Testes unitários dos casos de uso de Usuários, usando repositório em memória.

As funções de hash e verificação são injetadas. Nos testes unitários usa-se um
substituto determinístico com formato bcrypt; o fluxo completo com bcrypt real
fica no último teste do arquivo.
"""
import hashlib
import re

import pytest

from src.domain.exceptions import (
    AdministradorEmergenciaError,
    CredenciaisInvalidasError,
    PermissaoNegadaError,
    SenhaAtualIncorretaError,
    UsuarioJaExisteError,
    UsuarioNaoEncontradoError,
)
from src.domain.usuario import SENHA_INATIVO, SENHA_PADRAO, Usuario
from src.infrastructure.in_memory_repository import FakeUsuarioRepository
from src.infrastructure.security import gerar_hash_senha, verificar_senha
from src.use_cases.alterar_senha import AlterarSenha
from src.use_cases.atualizar_perfil import AtualizarPerfilUsuario
from src.use_cases.autenticar_usuario import AutenticarUsuario
from src.use_cases.cadastrar_usuario import CadastrarUsuario
from src.use_cases.deletar_usuario import DeletarUsuario
from src.use_cases.resetar_senha import ResetarSenha


def _gerar_hash_falso(senha: str) -> str:
    return "$2b$12$" + hashlib.sha256(senha.encode("utf-8")).hexdigest()[:53]


def _verificar_falso(senha: str, senha_hash: str) -> bool:
    return senha_hash == _gerar_hash_falso(senha)


def _usuario(
    username: str,
    senha: str,
    is_admin: bool = False,
    precisa_trocar_senha: bool = False,
) -> Usuario:
    return Usuario(
        username=username,
        nome_completo=f"Nome de {username}",
        senha_hash=_gerar_hash_falso(senha),
        is_admin=is_admin,
        precisa_trocar_senha=precisa_trocar_senha,
    )


def _repo_com(*usuarios: Usuario) -> FakeUsuarioRepository:
    repo = FakeUsuarioRepository()
    for usuario in usuarios:
        repo.salvar(usuario)
    return repo


# ---------- CadastrarUsuario ----------


def test_admin_cadastra_usuario_com_senha_padrao_hasheada_e_troca_obrigatoria():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    repo = _repo_com(admin)
    caso_de_uso = CadastrarUsuario(repo, _gerar_hash_falso)

    criado = caso_de_uso.executar(
        usuario_logado=admin, username="joao", nome_completo="João Silva"
    )

    persistido = repo.buscar_por_username("joao")
    assert persistido == criado
    assert criado.id is not None
    assert criado.nome_completo == "João Silva"
    assert criado.is_admin is False
    assert criado.precisa_trocar_senha is True
    assert criado.senha_hash == _gerar_hash_falso(SENHA_PADRAO)
    assert SENHA_PADRAO not in criado.senha_hash


def test_cadastro_gera_hash_da_senha_padrao_exatamente_uma_vez():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    chamadas = []

    def gerador_registrado(senha: str) -> str:
        chamadas.append(senha)
        return _gerar_hash_falso(senha)

    CadastrarUsuario(_repo_com(admin), gerador_registrado).executar(
        usuario_logado=admin, username="joao", nome_completo="João Silva"
    )

    assert chamadas == [SENHA_PADRAO]


def test_admin_pode_cadastrar_outro_administrador():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    repo = _repo_com(admin)

    criado = CadastrarUsuario(repo, _gerar_hash_falso).executar(
        usuario_logado=admin,
        username="maria",
        nome_completo="Maria",
        is_admin=True,
    )

    assert criado.is_admin is True


def test_usuario_comum_nao_pode_cadastrar_usuario():
    comum = _usuario("joao", "senha-do-joao")
    repo = _repo_com(comum)

    with pytest.raises(PermissaoNegadaError):
        CadastrarUsuario(repo, _gerar_hash_falso).executar(
            usuario_logado=comum, username="novo", nome_completo="Novo"
        )

    assert repo.buscar_por_username("novo") is None


def test_cadastro_com_username_existente_levanta_erro_sem_alterar_usuario_original():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    existente = _usuario("joao", "senha-original")
    repo = _repo_com(admin, existente)

    with pytest.raises(UsuarioJaExisteError):
        CadastrarUsuario(repo, _gerar_hash_falso).executar(
            usuario_logado=admin, username="joao", nome_completo="Outro"
        )

    assert repo.buscar_por_username("joao").senha_hash == _gerar_hash_falso("senha-original")


# ---------- AutenticarUsuario ----------


def test_credenciais_corretas_devolvem_usuario():
    repo = _repo_com(_usuario("joao", "senha-certa", precisa_trocar_senha=True))

    usuario = AutenticarUsuario(repo, _verificar_falso).executar("joao", "senha-certa")

    assert usuario.username == "joao"
    assert usuario.precisa_trocar_senha is True


def test_senha_incorreta_levanta_credenciais_invalidas():
    repo = _repo_com(_usuario("joao", "senha-certa"))

    with pytest.raises(CredenciaisInvalidasError):
        AutenticarUsuario(repo, _verificar_falso).executar("joao", "senha-errada")


def test_username_inexistente_levanta_credenciais_invalidas():
    with pytest.raises(CredenciaisInvalidasError):
        AutenticarUsuario(FakeUsuarioRepository(), _verificar_falso).executar("ninguem", "x")


# ---------- AlterarSenha ----------


def test_alterar_senha_com_senha_antiga_correta_troca_hash_e_libera_usuario():
    usuario = _usuario("joao", "senha-antiga", precisa_trocar_senha=True)
    repo = _repo_com(usuario)

    AlterarSenha(repo, _gerar_hash_falso, _verificar_falso).executar(
        usuario=usuario, senha_antiga="senha-antiga", nova_senha="senha-nova"
    )

    persistido = repo.buscar_por_id(usuario.id)
    assert _verificar_falso("senha-nova", persistido.senha_hash)
    assert not _verificar_falso("senha-antiga", persistido.senha_hash)
    assert persistido.precisa_trocar_senha is False


def test_alterar_senha_nao_armazena_nova_senha_em_texto_plano():
    usuario = _usuario("joao", "senha-antiga")
    repo = _repo_com(usuario)

    AlterarSenha(repo, _gerar_hash_falso, _verificar_falso).executar(
        usuario=usuario, senha_antiga="senha-antiga", nova_senha="senha-nova"
    )

    assert "senha-nova" not in repo.buscar_por_id(usuario.id).senha_hash


def test_alterar_senha_com_senha_antiga_incorreta_nao_altera_nada():
    usuario = _usuario("joao", "senha-antiga", precisa_trocar_senha=True)
    repo = _repo_com(usuario)
    hash_original = usuario.senha_hash

    with pytest.raises(SenhaAtualIncorretaError):
        AlterarSenha(repo, _gerar_hash_falso, _verificar_falso).executar(
            usuario=usuario, senha_antiga="errada", nova_senha="senha-nova"
        )

    persistido = repo.buscar_por_id(usuario.id)
    assert persistido.senha_hash == hash_original
    assert persistido.precisa_trocar_senha is True


# ---------- ResetarSenha ----------


def test_admin_reseta_senha_para_padrao_e_exige_troca():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    alvo = _usuario("joao", "senha-esquecida", precisa_trocar_senha=False)
    repo = _repo_com(admin, alvo)

    resetado = ResetarSenha(repo, _gerar_hash_falso).executar(
        usuario_logado=admin, username_alvo="joao"
    )

    persistido = repo.buscar_por_username("joao")
    assert persistido == resetado
    assert persistido.senha_hash == _gerar_hash_falso(SENHA_PADRAO)
    assert persistido.precisa_trocar_senha is True


def test_usuario_comum_nao_pode_resetar_senha_de_outro():
    comum = _usuario("maria", "senha-da-maria")
    alvo = _usuario("joao", "senha-do-joao")
    repo = _repo_com(comum, alvo)
    hash_original = alvo.senha_hash

    with pytest.raises(PermissaoNegadaError):
        ResetarSenha(repo, _gerar_hash_falso).executar(
            usuario_logado=comum, username_alvo="joao"
        )

    assert repo.buscar_por_username("joao").senha_hash == hash_original


def test_resetar_senha_de_usuario_inexistente_levanta_erro():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    repo = _repo_com(admin)

    with pytest.raises(UsuarioNaoEncontradoError):
        ResetarSenha(repo, _gerar_hash_falso).executar(
            usuario_logado=admin, username_alvo="ninguem"
        )


# ---------- AtualizarPerfilUsuario ----------


def test_atualizar_perfil_altera_nome_completo_e_persiste():
    usuario = _usuario("joao", "senha-do-joao")
    repo = _repo_com(usuario)

    atualizado = AtualizarPerfilUsuario(repo).executar(
        usuario=usuario, nome_completo="João da Silva"
    )

    persistido = repo.buscar_por_id(usuario.id)
    assert persistido == atualizado
    assert persistido.nome_completo == "João da Silva"


def test_atualizar_perfil_nao_altera_username_nem_senha():
    usuario = _usuario("joao", "senha-do-joao")
    repo = _repo_com(usuario)
    hash_original = usuario.senha_hash

    AtualizarPerfilUsuario(repo).executar(usuario=usuario, nome_completo="Outro Nome")

    persistido = repo.buscar_por_id(usuario.id)
    assert persistido.username == "joao"
    assert persistido.senha_hash == hash_original


def test_atualizar_perfil_remove_espacos_das_pontas_do_nome():
    usuario = _usuario("joao", "senha-do-joao")
    repo = _repo_com(usuario)

    AtualizarPerfilUsuario(repo).executar(usuario=usuario, nome_completo="  Maria Lima  ")

    assert repo.buscar_por_id(usuario.id).nome_completo == "Maria Lima"


@pytest.mark.parametrize("nome_invalido", ["", "   "])
def test_atualizar_perfil_com_nome_vazio_levanta_value_error_sem_alterar(nome_invalido):
    usuario = _usuario("joao", "senha-do-joao")
    repo = _repo_com(usuario)
    nome_original = usuario.nome_completo

    with pytest.raises(ValueError, match="nome_completo"):
        AtualizarPerfilUsuario(repo).executar(usuario=usuario, nome_completo=nome_invalido)

    assert usuario.nome_completo == nome_original
    assert repo.buscar_por_id(usuario.id).nome_completo == nome_original


# ---------- DeletarUsuario ----------


def test_admin_desativa_usuario_com_soft_delete():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    alvo = _usuario("joao", "senha-do-joao")
    repo = _repo_com(admin, alvo)
    id_alvo = alvo.id

    DeletarUsuario(repo).executar(usuario_logado=admin, username_alvo="joao")

    # O username original é liberado: buscar por "joao" já não o encontra.
    assert repo.buscar_por_username("joao") is None
    # O registro continua existindo (auditoria preservada), com o mesmo id.
    persistido = repo.buscar_por_id(id_alvo)
    assert persistido is not None
    # Username renomeado com sufixo de data e flag de inatividade marcada.
    assert re.fullmatch(r"joao_\d{8}", persistido.username)
    assert persistido.ativo is False
    # A senha foi invalidada com a lápide de exclusão.
    assert persistido.senha_hash == SENHA_INATIVO
    # O usuário some da listagem de ativos.
    assert all(u.username != "joao" for u in repo.listar_todos())
    assert all(u.ativo for u in repo.listar_todos())
    # O administrador segue intocado.
    assert repo.buscar_por_username("admin") is not None


def test_usuario_comum_nao_pode_excluir_outro():
    comum = _usuario("joao", "senha-do-joao")
    alvo = _usuario("maria", "senha-da-maria")
    repo = _repo_com(comum, alvo)

    with pytest.raises(PermissaoNegadaError):
        DeletarUsuario(repo).executar(usuario_logado=comum, username_alvo="maria")

    assert repo.buscar_por_username("maria") is not None


def test_deletar_usuario_inexistente_levanta_erro():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    repo = _repo_com(admin)

    with pytest.raises(UsuarioNaoEncontradoError):
        DeletarUsuario(repo).executar(usuario_logado=admin, username_alvo="ninguem")


def test_deletar_administrador_de_emergencia_e_bloqueado():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)

    with pytest.raises(AdministradorEmergenciaError, match="não pode ser excluído"):
        DeletarUsuario(_repo_com(admin)).executar(usuario_logado=admin, username_alvo="admin")


def test_resetar_senha_do_administrador_de_emergencia_e_bloqueado_pela_interface():
    admin = _usuario("admin", "senha-do-admin", is_admin=True)
    repo = _repo_com(admin)
    hash_original = admin.senha_hash

    with pytest.raises(AdministradorEmergenciaError, match="script CLI"):
        ResetarSenha(repo, _gerar_hash_falso).executar(
            usuario_logado=admin, username_alvo="admin"
        )

    assert repo.buscar_por_username("admin").senha_hash == hash_original


# ---------- fluxo completo com bcrypt real ----------


def test_fluxo_completo_com_bcrypt_real():
    repo = FakeUsuarioRepository()
    admin = repo.salvar(
        Usuario(
            username="admin",
            nome_completo="Administrador",
            senha_hash=gerar_hash_senha("senha-do-admin"),
            is_admin=True,
            precisa_trocar_senha=False,
        )
    )
    CadastrarUsuario(repo, gerar_hash_senha).executar(
        usuario_logado=admin, username="joao", nome_completo="João Silva"
    )

    # 1º login com a senha genérica: sistema exige troca.
    usuario = AutenticarUsuario(repo, verificar_senha).executar("joao", SENHA_PADRAO)
    assert usuario.precisa_trocar_senha is True

    AlterarSenha(repo, gerar_hash_senha, verificar_senha).executar(
        usuario=usuario, senha_antiga=SENHA_PADRAO, nova_senha="nova-senha-forte"
    )

    with pytest.raises(CredenciaisInvalidasError):
        AutenticarUsuario(repo, verificar_senha).executar("joao", SENHA_PADRAO)

    apos_troca = AutenticarUsuario(repo, verificar_senha).executar("joao", "nova-senha-forte")
    assert apos_troca.precisa_trocar_senha is False

    ResetarSenha(repo, gerar_hash_senha).executar(usuario_logado=admin, username_alvo="joao")

    apos_reset = AutenticarUsuario(repo, verificar_senha).executar("joao", SENHA_PADRAO)
    assert apos_reset.precisa_trocar_senha is True

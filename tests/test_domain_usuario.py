"""Testes unitários para a entidade de domínio Usuario (Bounded Context: Usuários e Acesso)."""
import pytest

from src.domain.exceptions import PermissaoNegadaError
from src.domain.usuario import SENHA_INATIVO, SENHA_PADRAO, Usuario

HASH_VALIDO = "$2b$12$" + "a" * 53
HASH_VALIDO_OUTRO = "$2a$12$" + "B" * 53


def _usuario(**kwargs) -> Usuario:
    dados = {
        "username": "joao",
        "nome_completo": "João Silva",
        "senha_hash": HASH_VALIDO,
        "is_admin": False,
    }
    dados.update(kwargs)
    return Usuario(**dados)


# ---------- criação e valores padrão ----------


def test_usuario_novo_precisa_trocar_senha_por_padrao():
    assert _usuario().precisa_trocar_senha is True


def test_usuario_novo_nao_tem_id_ate_ser_persistido():
    assert _usuario().id is None


def test_usuario_novo_e_ativo_por_padrao():
    assert _usuario().ativo is True


def test_lapide_de_soft_delete_e_aceita_como_hash_inativo():
    usuario = Usuario(
        username="joao",
        nome_completo="João Silva",
        senha_hash=SENHA_INATIVO,
    )

    assert usuario.senha_hash == SENHA_INATIVO
    # Continua ativo: a flag só muda na exclusão lógica, não na lápide em si.
    assert usuario.ativo is True


def test_senha_padrao_inicial_e_mudar_arroba_123():
    assert SENHA_PADRAO == "mudar@123"


# ---------- regras de senha (nunca texto plano) ----------


def test_senha_em_texto_plano_e_recusada_na_criacao():
    with pytest.raises(ValueError, match="bcrypt"):
        _usuario(senha_hash=SENHA_PADRAO)


@pytest.mark.parametrize(
    "hash_invalido",
    [
        "",
        "$2x$12$" + "a" * 53,  # variante bcrypt inválida
        "$2b$12$curto",
        "$2b$12$" + "a" * 52 + "!",  # caractere fora do alfabeto bcrypt
        "$2b$12$" + "a" * 54,  # tamanho incorreto
    ],
)
def test_hash_fora_do_formato_bcrypt_e_recusado(hash_invalido):
    with pytest.raises(ValueError, match="bcrypt"):
        _usuario(senha_hash=hash_invalido)


def test_alterar_senha_hash_recusa_texto_plano_sem_alterar_estado():
    usuario = _usuario(precisa_trocar_senha=True)

    with pytest.raises(ValueError, match="bcrypt"):
        usuario.alterar_senha_hash("nova-senha-em-texto")

    assert usuario.senha_hash == HASH_VALIDO
    assert usuario.precisa_trocar_senha is True


def test_redefinir_senha_hash_recusa_texto_plano_sem_alterar_estado():
    usuario = _usuario(precisa_trocar_senha=False)

    with pytest.raises(ValueError, match="bcrypt"):
        usuario.redefinir_senha_hash(SENHA_PADRAO)

    assert usuario.senha_hash == HASH_VALIDO
    assert usuario.precisa_trocar_senha is False


# ---------- regras de troca de senha ----------


def test_alterar_senha_hash_desmarca_troca_obrigatoria():
    usuario = _usuario(precisa_trocar_senha=True)

    usuario.alterar_senha_hash(HASH_VALIDO_OUTRO)

    assert usuario.senha_hash == HASH_VALIDO_OUTRO
    assert usuario.precisa_trocar_senha is False


def test_redefinir_senha_hash_marca_troca_obrigatoria():
    usuario = _usuario(precisa_trocar_senha=False)

    usuario.redefinir_senha_hash(HASH_VALIDO_OUTRO)

    assert usuario.senha_hash == HASH_VALIDO_OUTRO
    assert usuario.precisa_trocar_senha is True


# ---------- dados obrigatórios ----------


@pytest.mark.parametrize("campo", ["username", "nome_completo"])
@pytest.mark.parametrize("valor", ["", "   "])
def test_campos_obrigatorios_em_branco_sao_recusados(campo, valor):
    with pytest.raises(ValueError, match="obrigatório"):
        _usuario(**{campo: valor})


# ---------- autorização ----------


def test_garantir_admin_permite_administrador():
    _usuario(is_admin=True).garantir_admin()


def test_garantir_admin_recusa_usuario_comum():
    with pytest.raises(PermissaoNegadaError):
        _usuario(is_admin=False).garantir_admin()

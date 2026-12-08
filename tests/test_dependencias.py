"""Testes das funções de token JWT e da regra de troca de senha pendente."""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from src.domain.usuario import Usuario
from src.web.dependencias import (
    ALGORITMO_JWT,
    TrocaSenhaPendenteError,
    criar_token,
    decodificar_token,
    verificar_troca_senha_pendente,
)

HASH_VALIDO = "$2b$12$" + "a" * 53
CHAVE = "chave-de-teste-com-tamanho-suficiente-123"
OUTRA_CHAVE = "outra-chave-qualquer-com-tamanho-123"


def _usuario(precisa_trocar_senha: bool = False) -> Usuario:
    return Usuario(
        id=7,
        username="joao",
        nome_completo="João Silva",
        senha_hash=HASH_VALIDO,
        precisa_trocar_senha=precisa_trocar_senha,
    )


# ---------- criar_token / decodificar_token ----------


def test_token_criado_carrega_id_do_usuario_no_subject():
    payload = decodificar_token(criar_token(_usuario(), CHAVE), CHAVE)

    assert payload is not None
    assert payload["sub"] == "7"


def test_token_tem_expiracao_no_futuro():
    payload = decodificar_token(criar_token(_usuario(), CHAVE), CHAVE)

    assert payload["exp"] > datetime.now(timezone.utc).timestamp()


def test_token_usa_algoritmo_hs256():
    token = criar_token(_usuario(), CHAVE)

    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    assert ALGORITMO_JWT == "HS256"


def test_token_expirado_e_recusado():
    token = criar_token(_usuario(), CHAVE, minutos_validade=-1)

    assert decodificar_token(token, CHAVE) is None


def test_token_assinado_com_outra_chave_e_recusado():
    token = criar_token(_usuario(), CHAVE)

    assert decodificar_token(token, OUTRA_CHAVE) is None


def test_token_malformado_e_recusado():
    assert decodificar_token("nao.e.jwt", CHAVE) is None


def test_token_sem_subject_e_recusado():
    token = jwt.encode(
        {"exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        CHAVE,
        algorithm=ALGORITMO_JWT,
    )

    assert decodificar_token(token, CHAVE) is None


def test_criar_token_para_usuario_sem_id_levanta_erro():
    usuario = _usuario()
    usuario.id = None

    with pytest.raises(ValueError, match="id"):
        criar_token(usuario, CHAVE)


# ---------- verificar_troca_senha_pendente ----------


def test_troca_pendente_levanta_excecao_para_redirecionar():
    with pytest.raises(TrocaSenhaPendenteError):
        verificar_troca_senha_pendente(_usuario(precisa_trocar_senha=True))


def test_sem_troca_pendente_devolve_o_proprio_usuario():
    usuario = _usuario(precisa_trocar_senha=False)

    assert verificar_troca_senha_pendente(usuario) is usuario

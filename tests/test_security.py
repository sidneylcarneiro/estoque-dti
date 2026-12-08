"""Testes das funções utilitárias de segurança (hash bcrypt de senhas)."""
import pytest

from src.infrastructure.security import gerar_hash_senha, verificar_senha


@pytest.fixture(scope="module")
def hash_de_referencia():
    return gerar_hash_senha("segredo123")


def test_hash_nao_contem_a_senha_em_texto_plano(hash_de_referencia):
    assert "segredo123" not in hash_de_referencia


def test_hash_usa_formato_bcrypt(hash_de_referencia):
    assert hash_de_referencia.startswith("$2b$")
    assert len(hash_de_referencia) == 60


def test_mesma_senha_gera_hashes_diferentes_por_causa_do_salt():
    assert gerar_hash_senha("segredo123") != gerar_hash_senha("segredo123")


def test_verificar_senha_correta_retorna_true(hash_de_referencia):
    assert verificar_senha("segredo123", hash_de_referencia) is True


def test_verificar_senha_incorreta_retorna_false(hash_de_referencia):
    assert verificar_senha("outra-senha", hash_de_referencia) is False


def test_verificar_senha_vazia_retorna_false(hash_de_referencia):
    assert verificar_senha("", hash_de_referencia) is False


def test_verificar_senha_acima_do_limite_de_bytes_retorna_false(hash_de_referencia):
    assert verificar_senha("a" * 73, hash_de_referencia) is False


def test_verificar_com_hash_malformado_retorna_false():
    assert verificar_senha("segredo123", "nao-e-um-hash") is False


def test_gerar_hash_de_senha_vazia_levanta_erro():
    with pytest.raises(ValueError, match="vazia"):
        gerar_hash_senha("")


def test_gerar_hash_de_senha_acima_de_72_bytes_levanta_erro():
    with pytest.raises(ValueError, match="72 bytes"):
        gerar_hash_senha("a" * 73)


def test_limite_de_72_bytes_considera_caracteres_multibyte():
    # "á" ocupa 2 bytes em UTF-8: 37 caracteres ultrapassam 72 bytes.
    with pytest.raises(ValueError, match="72 bytes"):
        gerar_hash_senha("á" * 37)

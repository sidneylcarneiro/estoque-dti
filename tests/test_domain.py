"""Testes unitários para a entidade de domínio Insumo (Bounded Context: Gestão de Insumos)."""
import pytest

from src.domain.insumo import Insumo
from src.domain.exceptions import EstoqueInsuficienteError


def test_criacao_insumo_com_campos_basicos():
    insumo = Insumo(
        codigo_barras="INS-001",
        nome="Parafuso M6",
        categoria="Fixadores",
        estoque_minimo=10,
    )

    assert insumo.codigo_barras == "INS-001"
    assert insumo.nome == "Parafuso M6"
    assert insumo.categoria == "Fixadores"
    assert insumo.estoque_minimo == 10


def test_saldo_inicial_deve_ser_zero():
    insumo = Insumo(
        codigo_barras="INS-002",
        nome="Porca M6",
        categoria="Fixadores",
        estoque_minimo=5,
    )

    assert insumo.saldo == 0


def test_adicao_de_quantidade_aumenta_saldo():
    insumo = Insumo(
        codigo_barras="INS-003",
        nome="Arruela",
        categoria="Fixadores",
        estoque_minimo=2,
    )

    insumo.adicionar_quantidade(5)

    assert insumo.saldo == 5

    insumo.adicionar_quantidade(3)

    assert insumo.saldo == 8


def test_subtracao_de_quantidade_diminui_saldo():
    insumo = Insumo(
        codigo_barras="INS-004",
        nome="Bucha",
        categoria="Fixadores",
        estoque_minimo=1,
    )

    insumo.adicionar_quantidade(10)
    insumo.remover_quantidade(4)

    assert insumo.saldo == 6


def test_retirar_quantidade_maior_que_saldo_levanta_excecao():
    insumo = Insumo(
        codigo_barras="INS-005",
        nome="Rebite",
        categoria="Fixadores",
        estoque_minimo=1,
    )

    insumo.adicionar_quantidade(3)

    with pytest.raises(EstoqueInsuficienteError):
        insumo.remover_quantidade(5)

    # saldo não deve ter sido alterado
    assert insumo.saldo == 3


@pytest.mark.parametrize("quantidade_invalida", [0, -1, -10])
def test_adicionar_quantidade_menor_ou_igual_a_zero_levanta_value_error(quantidade_invalida):
    insumo = Insumo(
        codigo_barras="INS-006",
        nome="Porca",
        categoria="Fixadores",
        estoque_minimo=1,
    )

    with pytest.raises(ValueError, match="maior que zero"):
        insumo.adicionar_quantidade(quantidade_invalida)

    # saldo não deve ter sido alterado
    assert insumo.saldo == 0


@pytest.mark.parametrize("quantidade_invalida", [0, -1, -10])
def test_remover_quantidade_menor_ou_igual_a_zero_levanta_value_error(quantidade_invalida):
    insumo = Insumo(
        codigo_barras="INS-007",
        nome="Prego",
        categoria="Fixadores",
        estoque_minimo=1,
    )

    insumo.adicionar_quantidade(5)

    with pytest.raises(ValueError, match="maior que zero"):
        insumo.remover_quantidade(quantidade_invalida)

    # saldo não deve ter sido alterado
    assert insumo.saldo == 5


def test_insumo_aceita_url_de_imagem_opcional():
    insumo = Insumo(
        codigo_barras="INS-008",
        nome="Parafuso M6",
        categoria="Fixadores",
        estoque_minimo=1,
        imagem_url="https://example.com/foto.jpg",
    )

    assert insumo.imagem_url == "https://example.com/foto.jpg"


def test_insumo_tem_imagem_url_none_por_padrao():
    insumo = Insumo(
        codigo_barras="INS-009",
        nome="Porca M6",
        categoria="Fixadores",
        estoque_minimo=1,
    )

    assert insumo.imagem_url is None

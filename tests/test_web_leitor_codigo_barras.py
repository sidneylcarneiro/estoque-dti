"""Testes do leitor de código de barras USB nas telas Dar Entrada e Dar Saída.

O JavaScript em si roda no navegador (não é medido pela cobertura do Python); aqui conferimos
que o script é servido, incluído nas telas e que os atributos apontam para campos que existem.
"""
import re

URL_SCRIPT = "/static/js/leitor_codigo_barras.js"
# url_for gera URL absoluta com o host do cliente de teste (http://testserver).
TAG_SCRIPT = f'<script src="http://testserver{URL_SCRIPT}"></script>'


def _ids_da_pagina(texto: str) -> set[str]:
    return set(re.findall(r'\sid="([^"]+)"', texto))


def test_script_do_leitor_e_servido_pelo_static(cliente):
    resposta = cliente.get(URL_SCRIPT)

    assert resposta.status_code == 200
    assert "evento.preventDefault()" in resposta.text
    assert "evento.key !== 'Enter' && evento.keyCode !== 13" in resposta.text


def test_entrada_inclui_script_do_leitor_e_campos_com_proximo_campo(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert TAG_SCRIPT in texto
    assert 'data-leitor-codigo-barras data-proximo-campo="entrada-quantidade"' in texto
    # No cadastro de novo item a leitura é feita no modal: o campo principal é somente leitura.
    assert 'id="novo-codigo-barras" name="codigo_barras"' in texto


def test_saida_inclui_script_do_leitor_e_campo_com_proximo_campo(cliente, logar):
    logar("joao")

    texto = cliente.get("/saida").text

    assert TAG_SCRIPT in texto
    assert 'data-leitor-codigo-barras data-proximo-campo="saida-quantidade"' in texto


def test_proximo_campo_de_cada_leitor_existe_na_mesma_pagina(cliente, logar):
    logar("joao")

    for rota in ("/entrada", "/saida"):
        texto = cliente.get(rota).text
        ids = _ids_da_pagina(texto)
        alvos = re.findall(r'data-proximo-campo="([^"]+)"', texto)

        assert alvos, f"{rota} deveria ter ao menos um data-proximo-campo"
        for alvo in alvos:
            assert alvo in ids, f"{rota}: data-proximo-campo '{alvo}' não existe na página"


def test_script_do_leitor_nao_e_incluido_no_layout_base(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "leitor_codigo_barras.js" not in texto


def _tag_com_id(texto: str, id_: str) -> str:
    return re.search(rf'<[^>]*id="{re.escape(id_)}"[^>]*>', texto).group(0)


def test_entrada_troca_digitacao_do_codigo_por_campo_somente_leitura_e_botao(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text
    campo = _tag_com_id(texto, "novo-codigo-barras")
    botao = _tag_com_id(texto, "botao-bipar-codigo")

    assert "readonly" in campo
    assert 'name="codigo_barras"' in campo
    assert 'data-bs-toggle="modal"' in botao
    assert 'data-bs-target="#modal-leitor-codigo"' in botao
    assert "📷 Bipar Código</button>" in texto


def test_modal_do_leitor_tem_input_sem_name_e_fica_fora_do_formulario(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text
    entrada_modal = _tag_com_id(texto, "input-modal-codigo")

    assert 'id="modal-leitor-codigo"' in texto
    assert 'id="input-modal-codigo"' in entrada_modal
    # Sem name o input do modal não é enviado junto com o formulário de entrada.
    assert 'name="' not in entrada_modal
    assert texto.index('id="modal-leitor-codigo"') > texto.index("</form>")


def test_container_do_nome_guarda_somente_o_input_para_o_swap(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text
    container = re.search(r'<div id="container-input-nome">(.*?)</div>', texto, re.S).group(1)

    assert "<label" not in container
    assert 'name="nome"' in container


def test_entrada_dispara_a_consulta_ean_quando_o_codigo_e_lido(cliente, logar):
    logar("joao")

    campo = _tag_com_id(cliente.get("/entrada").text, "novo-codigo-barras")

    assert 'hx-get="/insumos/consulta-ean/"' in campo
    assert 'hx-trigger="codigoLido"' in campo
    assert 'hx-target="#container-input-nome"' in campo
    assert 'hx-swap="innerHTML"' in campo
    assert 'hx-indicator="#spinner-busca-ean"' in campo


def test_entrada_mostra_spinner_do_htmx_durante_a_consulta_ean(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text
    container = re.search(r'<div id="container-input-nome">(.*?)</div>', texto, re.S).group(1)

    assert (
        '<div id="spinner-busca-ean" class="htmx-indicator spinner-border spinner-border-sm text-primary ms-2"'
        ' role="status"><span class="visually-hidden">Buscando...</span></div>'
    ) in texto
    # O spinner fica fora do alvo do swap; dentro do container ele seria apagado pela resposta do HTMX.
    assert "spinner-busca-ean" not in container
    assert 'name="nome"' in container


def test_entrada_orienta_digitacao_manual_quando_o_nome_nao_e_preenchido(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert "Se o nome não for preenchido automaticamente, digite-o manualmente." in texto


def test_script_do_modal_foca_o_input_confirma_com_enter_e_avisa_o_htmx(cliente, logar):
    logar("joao")

    texto = cliente.get("/entrada").text

    assert "shown.bs.modal" in texto
    assert "if (evento.key !== 'Enter' && evento.keyCode !== 13) return;" in texto
    assert "campo.dispatchEvent(new CustomEvent('codigoLido', { bubbles: true }))" in texto
    assert "bootstrap.Modal.getOrCreateInstance(modal).hide()" in texto
    assert "evento.detail.path = '/insumos/consulta-ean/'" in texto

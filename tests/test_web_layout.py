"""Testes da camada de apresentação: navbar, menu do usuário, hx-boost, ícones e botões da tabela."""
from src.domain.usuario import Usuario


def _salvar_admin(usuarios, hash_senha) -> None:
    usuarios.salvar(
        Usuario(
            username="admin",
            nome_completo="Admin Geral",
            senha_hash=hash_senha,
            is_admin=True,
            precisa_trocar_senha=False,
        )
    )


def _cadastrar_parafuso(cliente) -> None:
    cliente.post(
        "/insumos",
        json={"codigo_barras": "PARAF-M6", "nome": "Parafuso M6", "categoria": "Fixadores", "estoque_minimo": 5},
    )


def test_body_ativa_hx_boost_para_navegacao_sem_recarregar(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert '<body class="bg-light" hx-boost="true">' in texto


def test_base_carrega_bootstrap_icons_com_integridade(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" in texto
    assert 'integrity="sha384-XGjxtQfXaH2tnPFa9x+ruJTuLE3Aa6LhHSWRr1XeTyhezb4abCG4ccI5AkVDxqC+"' in texto


def test_htmx_exibe_alertas_de_erro_de_negocio_em_vez_de_descarta_los(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'name="htmx-config"' in texto
    assert "(400|404|409|422)" in texto


def test_menu_de_usuario_comum_mostra_estoque_sem_gestao_de_usuarios(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'href="/"' in texto
    assert "📦 Estoque" in texto
    assert "👥 Gestão de Usuários" not in texto


def test_menu_de_admin_mostra_gestao_de_usuarios(cliente, logar, usuarios, hash_senha):
    _salvar_admin(usuarios, hash_senha)
    logar("admin")

    texto = cliente.get("/").text

    assert "📦 Estoque" in texto
    assert 'href="/usuarios"' in texto
    assert "👥 Gestão de Usuários" in texto


def test_dropdown_do_usuario_mostra_nome_avatar_e_acoes(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "João Silva" in texto
    assert '<span class="avatar-usuario" aria-hidden="true">JS</span>' in texto
    assert "Alterar Senha" in texto
    assert 'href="/usuarios/alterar-senha"' in texto
    assert "🚪 Sair" in texto
    assert 'href="/logout"' in texto


def test_login_nao_exibe_menu_de_usuario(cliente):
    texto = cliente.get("/login").text

    assert 'id="menu-principal"' not in texto
    assert "🚪 Sair" not in texto


def test_pagina_usuarios_estende_base_e_tem_link_de_volta_ao_estoque(cliente, logar, usuarios, hash_senha):
    _salvar_admin(usuarios, hash_senha)
    logar("admin")

    resposta = cliente.get("/usuarios")

    assert resposta.status_code == 200
    assert "<html" in resposta.text
    assert 'id="modal-novo-usuario"' in resposta.text
    assert "📦 Estoque" in resposta.text
    assert "bi-key" in resposta.text


def test_formulario_de_novo_usuario_fecha_modal_somente_em_sucesso_e_limpa_backdrop(cliente, logar, usuarios, hash_senha):
    _salvar_admin(usuarios, hash_senha)
    logar("admin")

    texto = cliente.get("/usuarios").text

    assert 'hx-on::after-request="if (event.detail.successful && [200, 201].includes(event.detail.xhr.status))' in texto
    assert "bootstrap.Modal.getOrCreateInstance(this.closest('.modal')).hide()" in texto
    assert "document.querySelectorAll('.modal-backdrop')" in texto
    assert "document.body.classList.remove('modal-open')" in texto



def test_pagina_alterar_senha_estende_base_e_mantem_menu(cliente, logar):
    logar("novato")

    resposta = cliente.get("/usuarios/alterar-senha")

    assert resposta.status_code == 200
    assert "<html" in resposta.text
    assert "🚪 Sair" in resposta.text
    assert 'name="nova_senha"' in resposta.text


def test_bootstrap_js_fica_no_head_com_defer_para_nao_reexecutar_no_hx_boost(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text
    url_bundle = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"
    inicio = texto.index(f'<script src="{url_bundle}"')
    tag = texto[inicio : texto.index("</script>", inicio)]

    assert texto.count(url_bundle) == 1
    assert inicio < texto.index("</head>")
    assert "defer" in tag
    assert 'integrity="sha384-YvpcrYf0tY3lHB60NNkmXc5s9fDVZLESaAA55NDzOxhy9GkcIdslK1eN7N6jIeHz"' in tag


def test_base_fecha_dropdowns_abertos_antes_do_hx_swap(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "document.addEventListener('htmx:beforeSwap'" in texto
    assert "document.querySelectorAll('.dropdown-menu.show')" in texto


def test_css_mostra_o_indicador_htmx_somente_durante_a_requisicao(cliente):
    resposta = cliente.get("/static/css/style.css")

    assert resposta.status_code == 200
    assert ".htmx-indicator {" in resposta.text
    assert "display: none;" in resposta.text
    assert ".htmx-request .htmx-indicator," in resposta.text
    assert ".htmx-request.htmx-indicator {" in resposta.text
    assert "display: inline-block;" in resposta.text


def test_css_forca_texto_preto_nas_tabelas_do_relatorio_pdf(cliente):
    """O relatório é renderizado sobre fundo branco: a tabela não pode herdar
    o texto claro do tema escuro do sistema."""
    resposta = cliente.get("/static/css/style.css")

    assert resposta.status_code == 200
    assert "#relatorio-pdf .table {" in resposta.text
    assert "color: #212529;" in resposta.text
    assert "#relatorio-pdf .table th {" in resposta.text
    assert "background-color: #f8f9fa;" in resposta.text


def test_base_tem_funcao_global_para_copiar_chave_da_nfe(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "function copiarChaveNFe(chave)" in texto
    assert "navigator.clipboard.writeText(chave)" in texto


def test_base_carrega_chart_js_do_cdn(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'src="https://cdn.jsdelivr.net/npm/chart.js"' in texto


def test_dashboard_tem_submenu_de_abas_com_graficos_e_busca(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'class="nav nav-tabs mb-4"' in texto
    assert 'id="aba-graficos-tab"' in texto
    assert 'id="aba-graficos"' in texto
    assert 'id="aba-busca-tab"' in texto
    assert 'id="aba-busca"' in texto


def test_dashboard_aba_relatorios_nao_existe_para_usuario_comum(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'id="aba-relatorios-tab"' not in texto
    assert "Relatórios" not in texto


def test_dashboard_aba_relatorios_existe_para_administrador(cliente, logar, usuarios, hash_senha):
    _salvar_admin(usuarios, hash_senha)
    logar("admin")

    texto = cliente.get("/").text

    assert 'id="aba-relatorios-tab"' in texto
    assert "📄 Relatórios" in texto
    assert 'id="aba-relatorios"' in texto


def test_aba_relatorios_tem_botao_pdf_e_tabelas_paginadas(cliente, logar, usuarios, hash_senha):
    _salvar_admin(usuarios, hash_senha)
    logar("admin")

    texto = cliente.get("/").text

    assert 'onclick="gerarPDF()"' in texto
    assert "Baixar Relatório Oficial (PDF)" in texto
    # Contêiner oculto do relatório (tabelas puras, sem canvas) com timbre branco.
    assert 'id="relatorio-pdf"' in texto
    assert 'class="d-none bg-white text-dark p-4"' in texto
    assert "logo_afya_largo.png" in texto
    assert 'class="relatorio-data-emissao"' in texto
    # Três páginas separadas pela quebra oficial do html2pdf.
    assert 'class="html2pdf__page-break"' in texto
    assert "Distribuição por Categoria" in texto
    assert "Saúde do Estoque" in texto
    assert "Top 5 Volumes" in texto
    # Tabelas puras e estilizadas para o PDF (texto escuro sobre fundo branco).
    assert 'class="table table-bordered table-sm text-dark"' in texto
    assert "<th scope=\"col\">Categoria</th>" in texto
    assert "<th scope=\"col\">Situação</th>" in texto
    assert "<th scope=\"col\">Item</th>" in texto


def test_base_carrega_html2pdf_do_cdn(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert (
        'src="https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js"'
        in texto
    )


def test_gerar_pdf_gera_tabelas_em_vez_de_capturar_canvas(cliente, logar, usuarios, hash_senha):
    _salvar_admin(usuarios, hash_senha)
    logar("admin")

    texto = cliente.get("/").text

    assert "function gerarPDF()" in texto
    assert "getElementById('relatorio-pdf')" in texto
    assert "margin: 10" in texto
    assert "filename: 'relatorio_estoque.pdf'" in texto
    assert "image: { type: 'jpeg', quality: 0.98 }" in texto
    assert "html2pdf().set(" in texto
    assert ".from(relatorio).save()" in texto
    assert "classList.remove('d-none')" in texto
    assert "classList.add('d-none')" in texto
    # A nova abordagem usa tabelas HTML puras: não captura mais o canvas do Chart.js.
    trecho_pdf = texto[texto.index("function gerarPDF()") :]
    assert "relatorio-data-emissao" in trecho_pdf
    assert "toDataURL" not in trecho_pdf
    assert "graficoDinamico" not in trecho_pdf


# ---------- SweetAlert2 e alertas modernos ----------


def test_base_carrega_sweetalert2_do_cdn(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert 'src="https://cdn.jsdelivr.net/npm/sweetalert2@11"' in texto


def test_base_tem_listener_global_mostrar_alerta(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "document.body.addEventListener('mostrarAlerta'" in texto
    assert "Swal.fire({" in texto
    assert "confirmButtonText: 'OK'" in texto
    assert "background: '#1e1e24'" in texto
    assert "color: '#fff'" in texto
    assert "limparFormId" in texto
    assert "form.reset()" in texto


def test_base_tem_funcao_de_confirmacao_de_exclusao_sweetalert(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert "function confirmarExclusaoInsumo(codigo)" in texto
    assert "htmx.ajax('DELETE'" in texto
    assert "/excluir/ui" in texto
    assert "showCancelButton" in texto


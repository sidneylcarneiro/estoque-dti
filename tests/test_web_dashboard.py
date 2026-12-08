"""Testes do Dashboard Gerencial: cards de métricas e gráfico de categorias (Chart.js).

As métricas (total no catálogo, itens em alerta e categorias ativas) são calculadas
na rota principal (GET /) a partir do listar_todos() e injetadas no template index.html.
"""
import json
import re

from starlette.requests import Request

from src.domain.insumo import Insumo
from src.domain.usuario import Usuario
from src.web.routers import templates as templates_dashboard


def _requisicao_fake(app) -> Request:
    """Request Starlette mínimo apenas para renderizar o template sem HTTP."""
    return Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "root_path": "",
            "headers": [],
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
            "app": app,
        }
    )


def _cadastrar(
    cliente, codigo_barras: str, nome: str, categoria: str, estoque_minimo: int = 5, saldo: int = 0
) -> None:
    cliente.post(
        "/insumos",
        json={
            "codigo_barras": codigo_barras,
            "nome": nome,
            "categoria": categoria,
            "estoque_minimo": estoque_minimo,
        },
    )
    if saldo > 0:
        cliente.post("/insumos/entrada", json={"codigo_barras": codigo_barras, "quantidade": saldo})


def _metricas(texto: str) -> dict:
    def capturar(campo: str) -> int:
        ocorrencia = re.search(rf'id="metric-{campo}"[^>]*>\s*(\d+)', texto)
        assert ocorrencia is not None, f"Métrica '{campo}' não renderizada no dashboard."
        return int(ocorrencia.group(1))

    return {
        "total": capturar("total"),
        "alertas": capturar("alerta"),
        "categorias": capturar("categorias"),
    }


def _dados_js(texto: str, nome_variavel: str) -> list:
    """Extrai o valor de uma variável JS injetada via `tojson` (ex.: dadosCategorias)."""
    padrao = rf"const {nome_variavel} = (\[.*?\]);"
    ocorrencias = re.findall(padrao, texto, re.DOTALL)
    assert ocorrencias, f"Variável JS '{nome_variavel}' com os dados do gráfico não encontrada."
    return json.loads(ocorrencias[0])


def _dados_grafico(texto: str) -> list:
    return _dados_js(texto, "dadosCategorias")


def test_dashboard_exige_login(cliente):
    assert cliente.get("/").status_code == 401


def test_dashboard_sem_insumos_mostra_metricas_zeradas(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    assert _metricas(texto) == {"total": 0, "alertas": 0, "categorias": 0}
    assert _dados_grafico(texto) == []
    assert _dados_js(texto, "dadosSituacao") == [
        {"situacao": "Em Alerta", "quantidade": 0},
        {"situacao": "Adequados", "quantidade": 0},
    ]
    assert _dados_js(texto, "dadosTop5") == []


def test_dashboard_conta_total_de_itens_cadastrados(cliente, logar):
    logar("joao")
    _cadastrar(cliente, "PARAF-M6", "Parafuso M6", "Ferramentas")
    _cadastrar(cliente, "CABO-CAT6", "Cabo de Rede", "Cabos")

    texto = cliente.get("/").text

    assert _metricas(texto)["total"] == 2


def test_dashboard_conta_itens_em_alerta_quando_saldo_igual_ou_abaixo_minimo(cliente, logar):
    """Em Alerta inclui saldo igual ou abaixo do estoque mínimo."""
    logar("joao")
    _cadastrar(cliente, "ITEM-A", "Item A", "Ferramentas", estoque_minimo=5, saldo=5)  # == mínimo → alerta
    _cadastrar(cliente, "ITEM-B", "Item B", "Ferramentas", estoque_minimo=5, saldo=6)  # acima → ok

    texto = cliente.get("/").text

    assert _metricas(texto)["alertas"] == 1
    span_alerta = re.search(r'<span[^>]*id="metric-alerta".*?</span>', texto, re.DOTALL).group(0)
    assert "text-danger" in span_alerta


def test_dashboard_nao_destaca_alertas_quando_nao_ha_itens_em_alerta(cliente, logar):
    logar("joao")

    texto = cliente.get("/").text

    span_alerta = re.search(r'<span[^>]*id="metric-alerta".*?</span>', texto, re.DOTALL).group(0)
    assert "text-danger" not in span_alerta


def test_dashboard_agrupa_itens_por_categoria_e_conta_categorias_ativas(cliente, logar):
    logar("joao")
    _cadastrar(cliente, "CABO-AZUL", "Cabo Azul", "Cabos", saldo=3)
    _cadastrar(cliente, "CABO-VERDE", "Cabo Verde", "Cabos", saldo=1)
    _cadastrar(cliente, "NOTEBOOK", "Notebook Dell", "Ativos", saldo=2)
    _cadastrar(cliente, "CHAVE-FENDA", "Chave de Fenda", "Ferramentas", saldo=2)

    texto = cliente.get("/").text

    assert _metricas(texto)["total"] == 4
    assert _metricas(texto)["categorias"] == 3
    assert _dados_grafico(texto) == [
        {"categoria": "Ativos", "quantidade": 1},
        {"categoria": "Cabos", "quantidade": 2},
        {"categoria": "Ferramentas", "quantidade": 1},
    ]


def test_dashboard_renderiza_cards_bootstrap_e_grafico_chartjs(cliente, logar):
    logar("joao")
    _cadastrar(cliente, "CABO-CAT6", "Cabo de Rede", "Cabos", saldo=3)

    texto = cliente.get("/").text

    assert 'class="row g-3 mb-4"' in texto
    assert "Total no Catálogo" in texto
    assert "Itens em Alerta" in texto
    assert "Categorias Ativas" in texto
    # Dropdown de alternância entre os tipos de gráfico.
    assert 'id="seletorGrafico"' in texto
    assert 'class="form-select bg-dark-card text-light border-secondary mb-4"' in texto
    assert 'value="categoria"' in texto
    assert "Distribuição por Categoria" in texto
    assert 'value="situacao"' in texto
    assert "Saúde do Estoque (Normal vs Alerta)" in texto
    assert 'value="top5"' in texto
    assert "Top 5 Maiores Volumes" in texto
    # Estrutura anti-distorção do Chart.js (container com altura fixa).
    assert 'class="chart-container" style="position: relative; height: 350px; width: 100%;"' in texto
    assert 'id="graficoDinamico"' in texto
    assert "new Chart(" in texto
    assert "type: 'bar'" in texto
    # Opções OBRIGATÓRIAS para não distorcer o gráfico.
    assert "responsive: true" in texto
    assert "maintainAspectRatio: false" in texto
    # A barra de destaque usa a cor institucional --afya-magenta (#E3006F).
    assert "--afya-magenta" in texto
    assert "#E3006F" in texto


def test_dashboard_agrega_dados_de_situacao_adequados_vs_em_alerta(cliente, logar):
    """dados_situacao: 'Em Alerta' (saldo <= mínimo) vs 'Adequados' (saldo > mínimo)."""
    logar("joao")
    _cadastrar(cliente, "ITEM-ALERTA", "Item Alerta", "Cabos", estoque_minimo=5, saldo=4)  # <= -> alerta
    _cadastrar(cliente, "ITEM-BORDA", "Item Borda", "Cabos", estoque_minimo=5, saldo=5)    # == -> alerta
    _cadastrar(cliente, "NOTEBOOK", "Notebook Dell", "Ativos", estoque_minimo=2, saldo=6)  # > -> adequado

    texto = cliente.get("/").text

    assert _dados_js(texto, "dadosSituacao") == [
        {"situacao": "Em Alerta", "quantidade": 2},
        {"situacao": "Adequados", "quantidade": 1},
    ]


def test_dashboard_agrega_top5_maiores_volumes(cliente, logar):
    """dados_top5: os 5 itens com maior saldo atual, ordenados do maior para o menor."""
    logar("joao")
    _cadastrar(cliente, "ITEM-1", "Item 1", "Cabos", saldo=10)
    _cadastrar(cliente, "ITEM-2", "Item 2", "Cabos", saldo=40)
    _cadastrar(cliente, "ITEM-3", "Item 3", "Cabos", saldo=3)
    _cadastrar(cliente, "ITEM-4", "Item 4", "Cabos", saldo=25)
    _cadastrar(cliente, "ITEM-5", "Item 5", "Cabos", saldo=8)
    _cadastrar(cliente, "ITEM-6", "Item 6", "Cabos", saldo=99)

    texto = cliente.get("/").text

    assert _dados_js(texto, "dadosTop5") == [
        {"nome": "Item 6", "saldo": 99},
        {"nome": "Item 2", "saldo": 40},
        {"nome": "Item 4", "saldo": 25},
        {"nome": "Item 1", "saldo": 10},
        {"nome": "Item 5", "saldo": 8},
    ]


def test_dashboard_top5_aceita_catalogo_menor_que_cinco(cliente, logar):
    """O corte do Top 5 nunca quebra com catálogo menor que 5 itens."""
    logar("joao")
    _cadastrar(cliente, "ITEM-1", "Item Único", "Cabos", saldo=7)

    texto = cliente.get("/").text

    assert _dados_js(texto, "dadosTop5") == [{"nome": "Item Único", "saldo": 7}]


def test_dashboard_injeta_dados_dos_graficos_e_alterna_dinamicamente(cliente, logar):
    """Variáveis JS com `tojson`, função renderizarGrafico e EventListener do dropdown."""
    logar("joao")
    _cadastrar(cliente, "CABO-CAT6", "Cabo de Rede", "Cabos", saldo=3)

    texto = cliente.get("/").text

    # Dados agregados no backend injetados como variáveis JS via `tojson`.
    assert "const dadosCategorias = " in texto
    assert "const dadosSituacao = " in texto
    assert "const dadosTop5 = " in texto
    assert "let meuGrafico = null;" in texto
    # Alternância dinâmica: destrói o gráfico anterior, recria e reage ao dropdown.
    assert "function renderizarGrafico(tipo)" in texto
    assert "if (meuGrafico) meuGrafico.destroy();" in texto
    assert "addEventListener('change'" in texto
    assert "renderizarGrafico(e.target.value)" in texto
    # Chamada no carregamento inicial da página.
    assert "renderizarGrafico(seletor.value)" in texto


def test_dashboard_com_repositorio_populado_nao_retorna_erro_500(cliente, logar, insumos):
    """A rota GET / não deve devolver 500 quando o repositório (mock) devolve itens."""
    logar("joao")
    insumos.salvar(
        Insumo(codigo_barras="CABO-CAT6", nome="Cabo de Rede", categoria="Cabos", estoque_minimo=3)
    )
    insumos.salvar(
        Insumo(codigo_barras="NOT-01", nome="Notebook Dell", categoria="Ativos", estoque_minimo=1)
    )

    resposta = cliente.get("/")

    assert resposta.status_code == 200
    assert "const dadosCategorias = " in resposta.text
    assert "const dadosSituacao = " in resposta.text
    assert "const dadosTop5 = " in resposta.text


def test_dashboard_renderiza_template_mesmo_sem_variaveis_de_grafico(cliente, usuarios):
    """Blindagem contra 'TypeError: Object of type Undefined is not JSON serializable'.

    Se o contexto do dashboard faltar com os dados do gráfico, o `default` antes do
    `tojson` deve injetar {} em vez de estourar TypeError (que virava 500 na rota).
    """
    usuario = usuarios.buscar_por_username("joao")

    html = templates_dashboard.get_template("index.html").render(
        request=_requisicao_fake(cliente.app),
        usuario=usuario,
        iniciais="JS",
        insumos=[],
        busca="",
        total_itens=0,
        total_em_alerta=0,
        categorias_ativas=0,
    )

    assert "const dadosCategorias = {};" in html
    assert "const dadosSituacao = {};" in html
    assert "const dadosTop5 = {};" in html


def test_dashboard_aba_relatorios_renderiza_tabelas_com_dados_agregados(
    cliente, logar, usuarios, hash_senha, insumos
):
    """O relatório paginado (admin) usa as 3 chaves do contexto para montar as
    tabelas de Categoria, Situação e Top 5 — sem erro 500 na rota principal."""
    usuarios.salvar(
        Usuario(
            username="admin",
            nome_completo="Admin Geral",
            senha_hash=hash_senha,
            is_admin=True,
            precisa_trocar_senha=False,
        )
    )
    logar("admin")

    cabo = Insumo(codigo_barras="CABO-1", nome="Cabo Azul", categoria="Cabos", estoque_minimo=5)
    cabo.adicionar_quantidade(8)
    insumos.salvar(cabo)
    insumos.salvar(
        Insumo(codigo_barras="TEC-1", nome="Teclado", categoria="Periféricos", estoque_minimo=2)
    )
    insumos.salvar(
        Insumo(codigo_barras="NOT-1", nome="Notebook", categoria="Ativos", estoque_minimo=1)
    )

    resposta = cliente.get("/")
    assert resposta.status_code == 200
    texto = resposta.text

    relatorio = texto[texto.index('id="relatorio-pdf"') : texto.index("<script>", texto.index('id="relatorio-pdf"'))]

    # Estrutura paginada: 2 quebras separando as 3 páginas.
    assert relatorio.count('class="html2pdf__page-break"') == 2
    assert "Distribuição por Categoria" in relatorio
    assert "Saúde do Estoque" in relatorio
    assert "Top 5 Volumes" in relatorio
    # Página 1 — agrupamento por categoria (ordenado alfabeticamente).
    assert "<td>Ativos</td>" in relatorio
    assert "<td>Cabos</td>" in relatorio
    assert "<td>Periféricos</td>" in relatorio
    # Página 2 — situação (Teclado e Notebook em alerta; Cabo Azul adequado).
    assert "<td>Em Alerta</td>" in relatorio
    assert "<td>Adequados</td>" in relatorio
    # Página 3 — Top 5 por saldo (Cabo Azul com 8 é o maior volume).
    assert "<td>Cabo Azul</td>" in relatorio
    assert '<td class="text-end">8</td>' in relatorio

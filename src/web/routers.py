"""Rotas REST do Bounded Context Gestão de Insumos.

Todas as rotas exigem usuário logado (cookie access_token) com troca de senha concluída.
O responsável por cadastro, entrada e saída é sempre o usuário logado, nunca um campo manual.
"""
from pathlib import Path
from html import escape
from typing import List, Optional

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from src.domain.categorias import CATEGORIAS_PADRONIZADAS
from src.domain.exceptions import (
    EstoqueInsuficienteError,
    InsumoComSaldoError,
    InsumoNaoEncontradoError,
)
from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.domain.usuario import Usuario
from src.infrastructure.ean_service import consultar_nome_por_ean
from src.interfaces.repository import InsumoRepositoryInterface
from src.use_cases.cadastrar_novo_insumo import CadastrarNovoInsumo
from src.use_cases.consultar_historico_insumo import ConsultarHistoricoInsumo
from src.use_cases.consultar_insumo import ConsultarInsumo
from src.use_cases.deletar_insumo import DeletarInsumo
from src.use_cases.editar_insumo import EditarInsumo
from src.use_cases.listar_insumos import ListarInsumos
from src.use_cases.registrar_entrada_de_estoque import RegistrarEntradaDeEstoque
from src.use_cases.registrar_saida_para_uso import RegistrarSaidaParaUso
from src.web.alertas import hx_trigger_mostrar_alerta
from src.web.dependencias import exigir_senha_atualizada

router = APIRouter(prefix="/insumos", tags=["Insumos"], dependencies=[Depends(exigir_senha_atualizada)])

pagina_router = APIRouter(tags=["Frontend"])
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


class NovoInsumoRequest(BaseModel):
    codigo_barras: str = Field(min_length=1)
    nome: str = Field(min_length=1)
    categoria: str = Field(min_length=1)
    estoque_minimo: int = Field(ge=0)


class InsumoResponse(BaseModel):
    codigo_barras: str
    nome: str
    categoria: str
    estoque_minimo: int
    saldo: int


class EntradaRequest(BaseModel):
    codigo_barras: str = Field(min_length=1)
    quantidade: int = Field(gt=0)


class SaidaRequest(BaseModel):
    codigo_barras: str = Field(min_length=1)
    quantidade: int = Field(gt=0)


class MovimentacaoResponse(BaseModel):
    codigo_barras: str
    tipo: str
    quantidade: int


def get_repositorio(request: Request) -> InsumoRepositoryInterface:
    return request.app.state.repositorio


def _para_resposta(insumo: Insumo) -> InsumoResponse:
    return InsumoResponse(
        codigo_barras=insumo.codigo_barras,
        nome=insumo.nome,
        categoria=insumo.categoria,
        estoque_minimo=insumo.estoque_minimo,
        saldo=insumo.saldo,
    )


@router.post("", response_model=InsumoResponse, status_code=201)
def cadastrar_insumo(
    dados: NovoInsumoRequest,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> InsumoResponse:
    insumo = CadastrarNovoInsumo(repositorio).executar(
        usuario_logado=usuario,
        codigo_barras=dados.codigo_barras,
        nome=dados.nome,
        categoria=dados.categoria,
        estoque_minimo=dados.estoque_minimo,
    )
    return _para_resposta(insumo)


@router.get("", response_model=List[InsumoResponse])
def listar_insumos(
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> List[InsumoResponse]:
    return [_para_resposta(i) for i in ListarInsumos(repositorio).executar()]


def _linhas_tabela(repositorio: InsumoRepositoryInterface, busca: Optional[str] = None) -> List[dict]:
    return [
        {
            "codigo_barras": i.codigo_barras,
            "nome": i.nome,
            "categoria": i.categoria,
            "estoque_minimo": i.estoque_minimo,
            "saldo": i.saldo,
            "abaixo_do_minimo": i.saldo < i.estoque_minimo,
        }
        for i in ListarInsumos(repositorio).executar(busca=busca)
    ]


@pagina_router.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    busca: Optional[str] = None,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    # Métricas do Dashboard Gerencial: sempre sobre a totalidade do catálogo (lista sem busca).
    todos = ListarInsumos(repositorio).executar()
    agrupados: dict = {}
    em_alerta = 0
    for insumo in todos:
        agrupados[insumo.categoria] = agrupados.get(insumo.categoria, 0) + 1
        if insumo.saldo <= insumo.estoque_minimo:
            em_alerta += 1
    # Dados preparados no backend para os gráficos dinâmicos da aba Gráficos, injetados
    # no template via `tojson` (variáveis dadosCategorias, dadosSituacao e dadosTop5).
    dados_categorias = [
        {"categoria": categoria, "quantidade": quantidade}
        for categoria, quantidade in sorted(agrupados.items())
    ]
    dados_situacao = [
        {"situacao": "Em Alerta", "quantidade": em_alerta},
        {"situacao": "Adequados", "quantidade": len(todos) - em_alerta},
    ]
    dados_top5 = sorted(
        ({"nome": insumo.nome, "saldo": insumo.saldo} for insumo in todos),
        key=lambda volume: volume["saldo"],
        reverse=True,
    )[:5]
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "insumos": _linhas_tabela(repositorio, busca),
            "usuario": usuario,
            "busca": busca or "",
            "total_itens": len(todos),
            "total_em_alerta": em_alerta,
            "categorias_ativas": len(agrupados),
            "dados_categorias": dados_categorias,
            "dados_situacao": dados_situacao,
            "dados_top5": dados_top5,
        },
    )


@router.get("/{codigo_barras}", response_model=InsumoResponse)
def consultar_insumo(
    codigo_barras: str,
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> InsumoResponse:
    return _para_resposta(ConsultarInsumo(repositorio).executar(codigo_barras=codigo_barras))


@router.get("/{codigo_barras}/resumo/ui", response_class=HTMLResponse)
def resumo_insumo_ui(
    codigo_barras: str,
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    try:
        insumo = ConsultarInsumo(repositorio).executar(codigo_barras=codigo_barras)
        html = f'<div class="text-success fw-bold">Item: {escape(insumo.nome)} (Saldo: {insumo.saldo})</div>'
        return HTMLResponse(html)
    except InsumoNaoEncontradoError:
        html = '<div class="text-danger fw-bold">⚠️ Código não cadastrado no sistema.</div>'
        return HTMLResponse(html, status_code=404)


@router.get("/{codigo_barras}/detalhes/ui", response_class=HTMLResponse)
def detalhes_insumo_ui(
    request: Request,
    codigo_barras: str,
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    """Modal HTMX com dados do insumo e suas movimentações (incl. notas fiscais)."""
    try:
        insumo = ConsultarInsumo(repositorio).executar(codigo_barras=codigo_barras)
        movimentacoes = ConsultarHistoricoInsumo(repositorio).executar(codigo_barras=codigo_barras)
    except InsumoNaoEncontradoError:
        html = '<div class="alert alert-danger mb-0" role="alert">⚠️ Insumo não encontrado.</div>'
        return HTMLResponse(html, status_code=404)
    return templates.TemplateResponse(
        request,
        "_detalhes_modal.html",
        {
            "insumo": insumo,
            "movimentacoes": movimentacoes,
            "notas_fiscais": [m for m in movimentacoes if m.dados_nota],
        },
    )


@router.get("/{codigo_barras}/editar/ui", response_class=HTMLResponse)
def editar_insumo_ui(
    request: Request,
    codigo_barras: str,
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    """Modal HTMX de edição do insumo, pré-preenchido com os dados atuais."""
    try:
        insumo = ConsultarInsumo(repositorio).executar(codigo_barras=codigo_barras)
    except InsumoNaoEncontradoError:
        html = '<div class="alert alert-danger mb-0" role="alert">⚠️ Insumo não encontrado.</div>'
        return HTMLResponse(html, status_code=404)
    return templates.TemplateResponse(
        request,
        "_editar_insumo_modal.html",
        {
            "insumo": insumo,
            "categorias_padronizadas": CATEGORIAS_PADRONIZADAS,
        },
    )


@router.post("/editar", response_class=HTMLResponse)
def editar_insumo(
    request: Request,
    codigo_barras: str = Form(""),
    nome: Optional[str] = Form(None),
    categoria: Optional[str] = Form(None),
    estoque_minimo: Optional[int] = Form(None),
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    """Salva as alterações de um insumo e devolve a tabela atualizada de volta ao HTMX."""
    try:
        EditarInsumo(repositorio).executar(
            codigo_barras=codigo_barras,
            nome=nome or "",
            categoria=categoria or "",
            estoque_minimo=estoque_minimo or 0,
        )
    except (InsumoNaoEncontradoError, ValueError) as erro:
        alerta = templates.TemplateResponse(
            request,
            "_alerta.html",
            {"mensagem": str(erro)},
            status_code=422,
        )
        alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
            "error", "Erro ao editar insumo", str(erro)
        )
        return alerta
    resposta = _tabela_ui(request, repositorio)
    resposta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
        "success",
        "Insumo atualizado",
        f"Os dados de {codigo_barras} foram atualizados com sucesso.",
        limpar_form_id="form-editar-insumo",
    )
    return resposta


@router.delete("/{codigo_barras}/excluir/ui", response_class=HTMLResponse)
def excluir_insumo_ui(
    request: Request,
    codigo_barras: str,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    """Soft delete via UI (HTMX): devolve a tabela atualizada e o pop-up de confirmação."""
    try:
        DeletarInsumo(repositorio).executar(codigo_barras=codigo_barras)
    except InsumoComSaldoError as erro:
        alerta = templates.TemplateResponse(
            request,
            "_alerta.html",
            {"mensagem": str(erro)},
            status_code=422,
        )
        alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
            "error", "Exclusão não permitida", str(erro)
        )
        return alerta
    except InsumoNaoEncontradoError as erro:
        alerta = templates.TemplateResponse(
            request,
            "_alerta.html",
            {"mensagem": str(erro)},
            status_code=404,
        )
        alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
            "error", "Insumo não encontrado", str(erro)
        )
        return alerta
    resposta = _tabela_ui(request, repositorio)
    resposta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
        "success",
        "Insumo excluído",
        f'O insumo {codigo_barras} foi excluído. O código de barras foi liberado para novos cadastros.',
    )
    return resposta


@router.delete("/{codigo_barras}", status_code=204)
def deletar_insumo(
    codigo_barras: str,
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> Response:
    DeletarInsumo(repositorio).executar(codigo_barras=codigo_barras)
    return Response(status_code=204)


@router.post("/entrada", response_model=MovimentacaoResponse)
def registrar_entrada(
    dados: EntradaRequest,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> MovimentacaoResponse:
    RegistrarEntradaDeEstoque(repositorio).executar(
        usuario_logado=usuario, codigo_barras=dados.codigo_barras, quantidade=dados.quantidade
    )
    return MovimentacaoResponse(codigo_barras=dados.codigo_barras, tipo="ENTRADA", quantidade=dados.quantidade)


@router.post("/saida", response_model=MovimentacaoResponse)
def registrar_saida(
    dados: SaidaRequest,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> MovimentacaoResponse:
    RegistrarSaidaParaUso(repositorio).executar(
        usuario_logado=usuario, codigo_barras=dados.codigo_barras, quantidade=dados.quantidade
    )
    return MovimentacaoResponse(codigo_barras=dados.codigo_barras, tipo="SAIDA", quantidade=dados.quantidade)


def _tabela_ui(
    request: Request, repositorio: InsumoRepositoryInterface, busca: Optional[str] = None
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "_tabela_insumos.html",
        {"insumos": _linhas_tabela(repositorio, busca), "busca": busca or ""},
    )


@router.get("/busca/ui", response_class=HTMLResponse)
def buscar_insumos_ui(
    request: Request,
    busca: Optional[str] = None,
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    # Busca reativa (HTMX): devolve somente a tabela filtrada por código de barras ou nome.
    return _tabela_ui(request, repositorio, busca)


def _html_campo_nome(nome: Optional[str]) -> str:
    # O HTMX troca apenas este input; o valor encontrado é escapado para não quebrar o HTML.
    valor = f' value="{escape(nome, quote=True)}"' if nome else ""
    return f'<input type="text" name="nome" id="nome" class="form-control" maxlength="255"{valor} required>'


@router.get("/consulta-ean/{codigo_barras}", response_class=HTMLResponse)
def consultar_ean_ui(codigo_barras: str) -> HTMLResponse:
    # Autocomplete do nome pelo código lido: se a API pública falhar, o campo volta vazio para digitação.
    return HTMLResponse(_html_campo_nome(consultar_nome_por_ean(codigo_barras)))

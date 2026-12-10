"""Telas de fluxo do estoque: Dar Entrada, Dar Saída e Histórico global.

Entrada aceita reposição de item existente ou cadastro de novo item no mesmo formulário.
Entrada e saída devolvem alertas de sucesso ou erro via HTMX, sem recarregar a tela.
"""
import os
import shutil
from datetime import date
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.domain.categorias import CATEGORIAS_PADRONIZADAS
from src.domain.exceptions import (
    EstoqueInsuficienteError,
    InsumoJaExisteError,
    InsumoNaoEncontradoError,
)
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.domain.usuario import Usuario
from src.interfaces.repository import InsumoRepositoryInterface
from src.use_cases.atualizar_imagem_insumo import AtualizarImagemInsumo
from src.use_cases.cadastrar_novo_insumo import CadastrarNovoInsumo
from src.use_cases.listar_insumos import ListarInsumos
from src.use_cases.listar_todas_movimentacoes import ListarTodasMovimentacoes
from src.use_cases.registrar_entrada_de_estoque import RegistrarEntradaDeEstoque
from src.use_cases.registrar_saida_para_uso import RegistrarSaidaParaUso
from src.web.dependencias import exigir_senha_atualizada
from src.web.routers import get_repositorio
from src.web.alertas import hx_trigger_mostrar_alerta

UPLOADS_DIR = Path(__file__).parent.parent / "uploads"

pagina_router = APIRouter(tags=["Frontend"])
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _alerta_erro(request: Request, mensagem: str, alvo: str, titulo: str) -> HTMLResponse:
    # 422 + HX-Retarget: o HTMX exibe o alerta no bloco indicado, sem trocar a tela.
    # O HX-Trigger dispara o pop-up moderno (SweetAlert2) do listener global.
    alerta = templates.TemplateResponse(
        request,
        "_alerta.html",
        {"mensagem": mensagem},
        status_code=422,
        headers={"HX-Retarget": alvo},
    )
    alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta("error", titulo, mensagem)
    return alerta


def _alerta_sucesso(
    request: Request,
    mensagem: str,
    alvo: str,
    titulo: str,
    limpar_form_id: Optional[str] = None,
) -> HTMLResponse:
    alerta = templates.TemplateResponse(
        request,
        "_alerta_sucesso.html",
        {"mensagem": mensagem},
        headers={"HX-Retarget": alvo},
    )
    alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
        "success", titulo, mensagem, limpar_form_id=limpar_form_id
    )
    return alerta


def _ler_data_recebimento(texto: str) -> Optional[date]:
    # Campo vazio = sem data informada. Data mal formatada vira erro de negócio (422), sem movimentar nada.
    if not texto.strip():
        return None
    try:
        return date.fromisoformat(texto.strip())
    except ValueError as erro:
        raise ValueError("Data de recebimento inválida.") from erro


def _validar_novo_item(codigo_barras: str, nome: str, categoria: str, estoque_minimo: int, quantidade: int) -> None:
    # Valida antes de cadastrar: senão um erro na quantidade deixaria um insumo sem entrada.
    if quantidade <= 0:
        raise ValueError("A quantidade a adicionar deve ser maior que zero.")
    if not (codigo_barras.strip() and nome.strip() and categoria.strip()):
        raise ValueError("Código de barras, nome e categoria são obrigatórios.")
    if categoria not in CATEGORIAS_PADRONIZADAS:
        raise ValueError(
            "Categoria inválida. Use uma das categorias padronizadas: "
            + ", ".join(CATEGORIAS_PADRONIZADAS)
            + "."
        )
    if estoque_minimo < 0:
        raise ValueError("O estoque mínimo não pode ser negativo.")


@pagina_router.get("/insumos/busca-local/ui", response_class=HTMLResponse)
def busca_local_insumo_ui(
    request: Request,
    termo: Optional[str] = None,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    """Busca universal de insumos por código de barras ou nome (HTMX)."""
    insumos = ListarInsumos(repositorio).executar(busca=termo)

    if not insumos:
        return HTMLResponse(
            '<ul class="dropdown-menu show w-100">'
            '<li class="dropdown-item text-danger">Nenhum item encontrado.</li>'
            '</ul>'
        )

    # Regra de Ouro (Leitor USB): exatamente 1 item e termo bate com código de barras
    if len(insumos) == 1 and termo is not None and termo.strip() == insumos[0].codigo_barras:
        insumo = insumos[0]
        return HTMLResponse(
            f"<script>selecionarInsumo('{insumo.codigo_barras}', '{insumo.nome}', '{insumo.saldo}');</script>"
        )

    # Múltiplos itens (ou 1 item sem correspondência exata de código de barras): dropdown Bootstrap
    itens_html = "".join(
        f'<li><a href="javascript:void(0)" class="dropdown-item" '
        f'onclick="selecionarInsumo(\'{i.codigo_barras}\', \'{i.nome}\', {i.saldo})">'
        f'{i.nome} (Saldo: {i.saldo})'
        f'</a></li>'
        for i in insumos
    )
    return HTMLResponse(f'<ul class="dropdown-menu show w-100">{itens_html}</ul>')


@pagina_router.get("/entrada", response_class=HTMLResponse)
def tela_entrada(
    request: Request,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "entrada.html",
        {
            "usuario": usuario,
            "insumos": ListarInsumos(repositorio).executar(),
            "categorias_padronizadas": CATEGORIAS_PADRONIZADAS,
            "hoje": date.today().isoformat(),
        },
    )


@pagina_router.post("/entrada", response_class=HTMLResponse)
def registrar_entrada_tela(
    request: Request,
    codigo_barras: str = Form(""),
    quantidade: int = Form(...),
    tipo_entrada: str = Form("existente"),
    nome: Optional[str] = Form(None),
    categoria: Optional[str] = Form(None),
    estoque_minimo: Optional[int] = Form(None),
    observacoes: Optional[str] = Form(None),
    data_recebimento: str = Form(""),
    dados_nota: Optional[str] = Form(None),
    imagem: UploadFile = File(None),
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    try:
        imagem_url: Optional[str] = None
        if imagem is not None and imagem.filename:
            os.makedirs(UPLOADS_DIR, exist_ok=True)
            extensao = Path(imagem.filename).suffix.lower() or ".jpg"
            caminho_arquivo = UPLOADS_DIR / f"{codigo_barras}{extensao}"
            with caminho_arquivo.open("wb") as buffer:
                shutil.copyfileobj(imagem.file, buffer)
            imagem_url = f"/uploads/{codigo_barras}{extensao}"

        data = _ler_data_recebimento(data_recebimento)
        if tipo_entrada == "existente":
            if not codigo_barras.strip():
                raise ValueError("Selecione um item na busca.")
            if imagem_url:
                AtualizarImagemInsumo(repositorio).executar(
                    codigo_barras=codigo_barras, imagem_url=imagem_url
                )
        if tipo_entrada == "novo":
            _validar_novo_item(
                codigo_barras,
                nome or "",
                categoria or "",
                estoque_minimo or 0,
                quantidade,
            )
            CadastrarNovoInsumo(repositorio).executar(
                usuario_logado=usuario,
                codigo_barras=codigo_barras,
                nome=nome or "",
                categoria=categoria or "",
                estoque_minimo=estoque_minimo or 0,
                imagem_url=imagem_url,
            )
        RegistrarEntradaDeEstoque(repositorio).executar(
            usuario_logado=usuario,
            codigo_barras=codigo_barras,
            quantidade=quantidade,
            observacoes=observacoes,
            data_recebimento=data,
            dados_nota=dados_nota,
        )
    except (InsumoNaoEncontradoError, InsumoJaExisteError, ValueError) as erro:
        return _alerta_erro(request, str(erro), "#alerta-entrada", "Erro ao registrar entrada")
    return _alerta_sucesso(
        request,
        f"Entrada de {quantidade} unidade(s) de {codigo_barras} registrada.",
        "#alerta-entrada",
        "Entrada registrada",
        limpar_form_id="form-entrada",
    )


@pagina_router.get("/saida", response_class=HTMLResponse)
def tela_saida(
    request: Request,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "saida.html",
        {"usuario": usuario, "insumos": ListarInsumos(repositorio).executar()},
    )


@pagina_router.post("/saida", response_class=HTMLResponse)
def registrar_saida_tela(
    request: Request,
    codigo_barras: str = Form(...),
    quantidade: int = Form(...),
    observacoes: Optional[str] = Form(None),
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    try:
        RegistrarSaidaParaUso(repositorio).executar(
            usuario_logado=usuario, codigo_barras=codigo_barras, quantidade=quantidade, observacoes=observacoes
        )
    except (InsumoNaoEncontradoError, EstoqueInsuficienteError, ValueError) as erro:
        return _alerta_erro(request, str(erro), "#alerta-saida", "Erro ao registrar saída")
    return _alerta_sucesso(
        request,
        f"Saída de {quantidade} unidade(s) de {codigo_barras} registrada.",
        "#alerta-saida",
        "Saída registrada",
        limpar_form_id="form-saida",
    )


@pagina_router.get("/historico", response_class=HTMLResponse)
def tela_historico(
    request: Request,
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: InsumoRepositoryInterface = Depends(get_repositorio),
) -> HTMLResponse:
    movimentacoes = ListarTodasMovimentacoes(repositorio).executar()
    return templates.TemplateResponse(
        request,
        "historico.html",
        {"usuario": usuario, "linhas": _linhas_historico_geral(movimentacoes)},
    )


def _linhas_historico_geral(movimentacoes: List[Movimentacao]) -> List[dict]:
    return [
        {
            "criado_em": m.criado_em.strftime("%d/%m/%Y %H:%M") if m.criado_em else "—",
            "codigo_barras": m.codigo_barras,
            "tipo": "Entrada" if m.tipo == TipoMovimentacao.ENTRADA else "Saída",
            "quantidade": m.quantidade,
            "usuario": m.usuario_nome or "—",
            "nome_item": m.nome_item or "—",
            "observacoes": m.observacoes or "—",
            "nota_fiscal": m.dados_nota or "—",
        }
        for m in movimentacoes
    ]

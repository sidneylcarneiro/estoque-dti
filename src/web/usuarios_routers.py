"""Painel administrativo de usuários: listagem, cadastro e reset de senha (somente admins)."""
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from src.domain.exceptions import UsuarioJaExisteError, UsuarioNaoEncontradoError
from src.domain.usuario import SENHA_PADRAO, Usuario
from src.infrastructure.security import gerar_hash_senha
from src.interfaces.usuario_repository import UsuarioRepositoryInterface
from src.use_cases.cadastrar_usuario import CadastrarUsuario
from src.use_cases.deletar_usuario import DeletarUsuario
from src.use_cases.resetar_senha import ResetarSenha
from src.web.alertas import hx_trigger_mostrar_alerta
from src.web.dependencias import (
    exigir_admin,
    obter_repositorio_usuarios,
)

router = APIRouter(prefix="/usuarios", tags=["Usuários"])
pagina_router = APIRouter(tags=["Usuários"])
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _tabela(request: Request, repositorio: UsuarioRepositoryInterface) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "_tabela_usuarios.html",
        {"usuarios": repositorio.listar_todos()},
    )


@pagina_router.get("/usuarios", response_class=HTMLResponse)
def tela_usuarios(
    request: Request,
    usuario: Usuario = Depends(exigir_admin),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "usuarios.html",
        {"usuarios": repositorio.listar_todos(), "usuario": usuario, "erro": None},
    )


@router.post("", response_class=HTMLResponse)
def cadastrar_usuario(
    request: Request,
    username: str = Form(""),
    nome_completo: str = Form(""),
    is_admin: bool = Form(...),
    usuario: Usuario = Depends(exigir_admin),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
) -> HTMLResponse:
    try:
        CadastrarUsuario(repositorio, gerar_hash_senha).executar(
            usuario_logado=usuario,
            username=username,
            nome_completo=nome_completo,
            is_admin=is_admin,
        )
    except UsuarioJaExisteError as erro:
        alerta = templates.TemplateResponse(
            request,
            "_alerta.html",
            {"mensagem": str(erro)},
            status_code=409,
            headers={"HX-Retarget": "#alerta-novo-usuario"},
        )
        alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
            "error", "Falha ao cadastrar", str(erro)
        )
        return alerta
    except ValueError as erro:
        alerta = templates.TemplateResponse(
            request,
            "_alerta.html",
            {"mensagem": str(erro)},
            status_code=422,
            headers={"HX-Retarget": "#alerta-novo-usuario"},
        )
        alerta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
            "error", "Falha ao cadastrar", str(erro)
        )
        return alerta
    resposta = _tabela(request, repositorio)
    resposta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
        "success",
        "Usuário cadastrado",
        f"Usuário {username} criado. Senha inicial provisória: {SENHA_PADRAO}.",
        limpar_form_id="form-novo-usuario",
    )
    return resposta


@router.post("/{username}/reset", response_class=HTMLResponse)
def resetar_senha(
    request: Request,
    username: str,
    usuario: Usuario = Depends(exigir_admin),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
) -> HTMLResponse:
    try:
        ResetarSenha(repositorio, gerar_hash_senha).executar(
            usuario_logado=usuario,
            username_alvo=username,
        )
    except UsuarioNaoEncontradoError as erro:
        return templates.TemplateResponse(
            request, "_alerta.html", {"mensagem": str(erro)}, status_code=404
        )
    resposta = templates.TemplateResponse(
        request,
        "_toast.html",
        {"mensagem": f"Senha resetada para {SENHA_PADRAO}"},
    )
    resposta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
        "success",
        "Senha resetada",
        f"Senha do usuário {username} redefinida para {SENHA_PADRAO}. "
        "Troca obrigatória no próximo login.",
    )
    return resposta


@router.delete("/{username}", response_class=HTMLResponse)
def _deletar_usuario(
    request: Request,
    username: str,
    usuario: Usuario = Depends(exigir_admin),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
) -> HTMLResponse:
    try:
        DeletarUsuario(repositorio).executar(
            usuario_logado=usuario,
            username_alvo=username,
        )
    except UsuarioNaoEncontradoError as erro:
        return templates.TemplateResponse(
            request, "_alerta.html", {"mensagem": str(erro)}, status_code=404
        )
    resposta = _tabela(request, repositorio)
    resposta.headers["HX-Trigger"] = hx_trigger_mostrar_alerta(
        "success",
        "Usuário excluído",
        f"O usuário {username} foi desativado e não pode mais acessar o sistema.",
    )
    return resposta

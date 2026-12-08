"""Rotas de autenticação: login, logout e troca de senha do próprio usuário."""
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from src.domain.exceptions import CredenciaisInvalidasError, SenhaAtualIncorretaError
from src.domain.usuario import Usuario
from src.infrastructure.security import gerar_hash_senha, verificar_senha
from src.interfaces.usuario_repository import UsuarioRepositoryInterface
from src.use_cases.alterar_senha import AlterarSenha
from src.use_cases.atualizar_perfil import AtualizarPerfilUsuario
from src.use_cases.autenticar_usuario import AutenticarUsuario
from src.web.dependencias import (
    NOME_COOKIE,
    criar_token,
    exigir_senha_atualizada,
    obter_chave_jwt,
    obter_repositorio_usuarios,
    obter_usuario_atual,
)

router = APIRouter(tags=["Autenticação"])
pagina_auth_router = APIRouter(tags=["Autenticação"])
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _eh_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def _responder_com_cookie(request: Request, token: str) -> Response:
    if _eh_htmx(request):
        resposta = Response(status_code=200, headers={"HX-Redirect": "/"})
    else:
        resposta = Response(status_code=303, headers={"Location": "/"})
    resposta.set_cookie(NOME_COOKIE, token, httponly=True, samesite="lax")
    return resposta


@pagina_auth_router.get("/login", response_class=HTMLResponse)
def tela_login(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "login.html", {"erro": None})


@router.post("/login", response_class=HTMLResponse)
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
    chave_secreta: str = Depends(obter_chave_jwt),
) -> Response:
    caso_de_uso = AutenticarUsuario(repositorio, verificar_senha)
    try:
        usuario = caso_de_uso.executar(username=username, senha=password)
    except CredenciaisInvalidasError as erro:
        # Com HTMX, só o alerta é trocado na tela (200); sem HTMX, página completa com 401.
        if _eh_htmx(request):
            return templates.TemplateResponse(
                request, "_alerta.html", {"mensagem": str(erro)}, status_code=200
            )
        return templates.TemplateResponse(
            request, "login.html", {"erro": str(erro)}, status_code=401
        )
    return _responder_com_cookie(request, criar_token(usuario, chave_secreta))


@router.get("/logout")
def logout(request: Request) -> Response:
    destino = "/login"
    if _eh_htmx(request):
        resposta = Response(status_code=200, headers={"HX-Redirect": destino})
    else:
        resposta = Response(status_code=303, headers={"Location": destino})
    resposta.delete_cookie(NOME_COOKIE, httponly=True, samesite="lax")
    return resposta


@pagina_auth_router.get("/usuarios/alterar-senha", response_class=HTMLResponse)
def tela_alterar_senha(
    request: Request,
    usuario: Usuario = Depends(obter_usuario_atual),
) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "alterar_senha.html", {"erro": None, "usuario": usuario}
    )


@router.post("/usuarios/alterar-senha", response_class=HTMLResponse)
def alterar_senha(
    request: Request,
    senha_atual: str = Form(""),
    nova_senha: str = Form(""),
    nova_senha_confirmacao: str = Form(""),
    usuario: Usuario = Depends(obter_usuario_atual),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
) -> Response:
    if nova_senha != nova_senha_confirmacao:
        return templates.TemplateResponse(
            request,
            "alterar_senha.html",
            {"erro": "As senhas não coincidem.", "usuario": usuario},
            status_code=422,
        )
    caso_de_uso = AlterarSenha(repositorio, gerar_hash_senha, verificar_senha)
    try:
        caso_de_uso.executar(usuario=usuario, senha_antiga=senha_atual, nova_senha=nova_senha)
    except SenhaAtualIncorretaError as erro:
        return templates.TemplateResponse(
            request, "alterar_senha.html", {"erro": str(erro), "usuario": usuario}, status_code=400
        )
    except ValueError as erro:
        return templates.TemplateResponse(
            request, "alterar_senha.html", {"erro": str(erro), "usuario": usuario}, status_code=422
        )
    if _eh_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": "/"})
    return Response(status_code=303, headers={"Location": "/"})


@pagina_auth_router.get("/perfil", response_class=HTMLResponse)
def tela_perfil(
    request: Request,
    usuario: Usuario = Depends(exigir_senha_atualizada),
) -> HTMLResponse:
    return templates.TemplateResponse(request, "perfil.html", {"usuario": usuario})


@router.post("/perfil", response_class=HTMLResponse)
def atualizar_perfil(
    request: Request,
    nome_completo: str = Form(""),
    usuario: Usuario = Depends(exigir_senha_atualizada),
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
) -> HTMLResponse:
    try:
        AtualizarPerfilUsuario(repositorio).executar(usuario=usuario, nome_completo=nome_completo)
    except ValueError as erro:
        return templates.TemplateResponse(
            request, "_alerta.html", {"mensagem": str(erro)}, status_code=422
        )
    return templates.TemplateResponse(
        request, "_alerta_sucesso.html", {"mensagem": "Perfil atualizado!"}
    )

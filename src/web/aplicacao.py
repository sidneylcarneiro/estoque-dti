"""Composição da aplicação FastAPI de Gestão de Insumos e Usuários.

Não lê variáveis de ambiente nem cria conexões no import: tudo é injetado em create_app().
"""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from src.domain.exceptions import (
    AdministradorEmergenciaError,
    EstoqueInsuficienteError,
    InsumoComSaldoError,
    InsumoJaExisteError,
    InsumoNaoEncontradoError,
    PermissaoNegadaError,
)
from src.interfaces.repository import InsumoRepositoryInterface
from src.interfaces.usuario_repository import UsuarioRepositoryInterface
from src.web.auth_routers import pagina_auth_router, router as auth_router
from src.web.usuarios_routers import pagina_router as usuarios_pagina_router, router as usuarios_router
from src.web.dependencias import TrocaSenhaPendenteError
from src.web.fluxos_routers import pagina_router as fluxos_pagina_router
from src.web.routers import pagina_router, router

STATIC_DIR = Path(__file__).parent / "static"
UPLOADS_DIR = Path(__file__).parent.parent / "uploads"


def _eh_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def _eh_pagina(request: Request) -> bool:
    return "text/html" in request.headers.get("accept", "")


def _tratar_http(request: Request, exc: HTTPException) -> Response:
    # 401 em páginas redireciona para o login; em API devolve JSON com o detalhe.
    if exc.status_code == 401:
        if _eh_htmx(request):
            return Response(status_code=200, headers={"HX-Redirect": "/login"})
        if _eh_pagina(request):
            return RedirectResponse("/login", status_code=303)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


def _tratar_troca_pendente(request: Request, exc: TrocaSenhaPendenteError) -> Response:
    destino = "/usuarios/alterar-senha"
    if _eh_htmx(request):
        return Response(status_code=200, headers={"HX-Redirect": destino})
    if _eh_pagina(request):
        return RedirectResponse(destino, status_code=303)
    return JSONResponse(status_code=403, content={"detail": str(exc)})


def _tratar_estoque_insuficiente(_: Request, exc: EstoqueInsuficienteError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


def _tratar_insumo_nao_encontrado(_: Request, exc: InsumoNaoEncontradoError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


def _tratar_insumo_ja_existe(_: Request, exc: InsumoJaExisteError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


def _tratar_insumo_com_saldo(_: Request, exc: InsumoComSaldoError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


def _tratar_permissao_negada(_: Request, exc: PermissaoNegadaError) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": str(exc)})


def _tratar_administrador_emergencia(
    _: Request, exc: AdministradorEmergenciaError
) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": str(exc)})


def _tratar_validacao(_: Request, exc: RequestValidationError) -> HTMLResponse:
    # O navegador/HTMX ignora JSON em formulários: converte o erro de validação do
    # FastAPI em um fragmento HTML 422 que o HTMX exibe no alvo da requisição.
    return HTMLResponse(
        '<div class="alert alert-danger mb-0" role="alert">⚠️ Erro de validação: Verifique os campos do formulário.</div>',
        status_code=422,
    )


def create_app(
    repositorio: InsumoRepositoryInterface,
    repositorio_usuarios: UsuarioRepositoryInterface,
    chave_jwt: str,
) -> FastAPI:
    app = FastAPI(title="Gestão de Insumos", version="0.1.0")
    app.state.repositorio = repositorio
    app.state.repositorio_usuarios = repositorio_usuarios
    app.state.chave_jwt = chave_jwt

    app.add_exception_handler(HTTPException, _tratar_http)
    app.add_exception_handler(TrocaSenhaPendenteError, _tratar_troca_pendente)
    app.add_exception_handler(EstoqueInsuficienteError, _tratar_estoque_insuficiente)
    app.add_exception_handler(InsumoNaoEncontradoError, _tratar_insumo_nao_encontrado)
    app.add_exception_handler(InsumoJaExisteError, _tratar_insumo_ja_existe)
    app.add_exception_handler(InsumoComSaldoError, _tratar_insumo_com_saldo)
    app.add_exception_handler(PermissaoNegadaError, _tratar_permissao_negada)
    app.add_exception_handler(AdministradorEmergenciaError, _tratar_administrador_emergencia)
    app.add_exception_handler(RequestValidationError, _tratar_validacao)

    app.include_router(auth_router)
    app.include_router(pagina_auth_router)
    app.include_router(usuarios_router)
    app.include_router(usuarios_pagina_router)
    app.include_router(router)
    app.include_router(pagina_router)
    app.include_router(fluxos_pagina_router)
    # Garante que a pasta de uploads exista antes de montá-la como estática.
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app

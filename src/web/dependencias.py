"""Autenticação por token JWT e regra de troca de senha pendente (camada web).

As funções recebem a chave de assinatura por parâmetro, sem ler configuração
global, para que a camada de composição decida de onde ela vem.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request

from src.domain.usuario import Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface

ALGORITMO_JWT = "HS256"
MINUTOS_VALIDADE_PADRAO = 30


class TrocaSenhaPendenteError(Exception):
    """Levantada quando o usuário precisa trocar a senha antes de acessar o sistema."""

    pass


def criar_token(
    usuario: Usuario,
    chave_secreta: str,
    minutos_validade: int = MINUTOS_VALIDADE_PADRAO,
) -> str:
    if usuario.id is None:
        raise ValueError("Não é possível gerar token para um usuário sem id.")
    expiracao = datetime.now(timezone.utc) + timedelta(minutes=minutos_validade)
    payload = {"sub": str(usuario.id), "exp": expiracao}
    return jwt.encode(payload, chave_secreta, algorithm=ALGORITMO_JWT)


def decodificar_token(token: str, chave_secreta: str) -> Optional[dict]:
    """Devolve o payload do token válido ou None (assinatura, expiração ou formato inválidos)."""
    try:
        return jwt.decode(
            token,
            chave_secreta,
            algorithms=[ALGORITMO_JWT],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        return None


def verificar_troca_senha_pendente(usuario: Usuario) -> Usuario:
    if usuario.precisa_trocar_senha:
        raise TrocaSenhaPendenteError("É necessário trocar a senha antes de continuar.")
    return usuario


NOME_COOKIE = "access_token"


def obter_repositorio_usuarios(request: Request) -> UsuarioRepositoryInterface:
    return request.app.state.repositorio_usuarios


def obter_chave_jwt(request: Request) -> str:
    return request.app.state.chave_jwt


def obter_usuario_atual(
    request: Request,
    repositorio: UsuarioRepositoryInterface = Depends(obter_repositorio_usuarios),
    chave_secreta: str = Depends(obter_chave_jwt),
) -> Usuario:
    """Lê o cookie access_token, valida o JWT e devolve o usuário; senão levanta 401."""
    token = request.cookies.get(NOME_COOKIE)
    payload = decodificar_token(token, chave_secreta) if token else None
    if payload is None:
        raise HTTPException(status_code=401, detail="Não autenticado.")
    usuario = repositorio.buscar_por_id(int(payload["sub"]))
    if usuario is None:
        raise HTTPException(status_code=401, detail="Não autenticado.")
    return usuario


def exigir_senha_atualizada(usuario: Usuario = Depends(obter_usuario_atual)) -> Usuario:
    """Dependência para rotas de negócio: bloqueia usuário com troca de senha pendente."""
    return verificar_troca_senha_pendente(usuario)


def exigir_admin(usuario: Usuario = Depends(exigir_senha_atualizada)) -> Usuario:
    """Dependência para rotas administrativas: bloqueia usuários que não são admin."""
    usuario.garantir_admin()
    return usuario

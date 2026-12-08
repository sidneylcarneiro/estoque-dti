"""Caso de uso: autenticar usuário por username e senha em texto puro."""
from typing import Callable

from src.domain.exceptions import CredenciaisInvalidasError
from src.domain.usuario import Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class AutenticarUsuario:
    def __init__(
        self,
        repositorio: UsuarioRepositoryInterface,
        verificar_senha: Callable[[str, str], bool],
    ) -> None:
        self._repositorio = repositorio
        self._verificar_senha = verificar_senha

    def executar(self, username: str, senha: str) -> Usuario:
        usuario = self._repositorio.buscar_por_username(username)
        # Mesma mensagem para usuário inexistente e senha errada, para não revelar contas válidas.
        if usuario is None or not self._verificar_senha(senha, usuario.senha_hash):
            raise CredenciaisInvalidasError("Usuário ou senha inválidos.")
        return usuario

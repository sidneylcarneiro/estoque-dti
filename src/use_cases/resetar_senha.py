"""Caso de uso: administrador reseta a senha de um usuário para a senha padrão.

O administrador de emergência fixo ('admin') não pode ter a senha resetada pela
interface: apenas o script de CLI (break-glass) está autorizado a fazê-lo.
"""
from typing import Callable

from src.domain.exceptions import (
    AdministradorEmergenciaError,
    UsuarioNaoEncontradoError,
)
from src.domain.usuario import SENHA_PADRAO, USERNAME_ADMIN_EMERGENCIA, Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class ResetarSenha:
    def __init__(
        self,
        repositorio: UsuarioRepositoryInterface,
        gerar_hash_senha: Callable[[str], str],
    ) -> None:
        self._repositorio = repositorio
        self._gerar_hash_senha = gerar_hash_senha

    def executar(self, usuario_logado: Usuario, username_alvo: str) -> Usuario:
        usuario_logado.garantir_admin()

        if username_alvo == USERNAME_ADMIN_EMERGENCIA:
            raise AdministradorEmergenciaError(
                "O administrador de emergência não pode ter a senha resetada pela interface; use o script CLI."
            )

        alvo = self._repositorio.buscar_por_username(username_alvo)
        if alvo is None:
            raise UsuarioNaoEncontradoError(f"Usuário '{username_alvo}' não encontrado.")

        alvo.redefinir_senha_hash(self._gerar_hash_senha(SENHA_PADRAO))
        return self._repositorio.salvar(alvo)

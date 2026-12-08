"""Caso de uso: administrador desativa (soft delete) um usuário do sistema.

Em vez de excluir fisicamente a linha — o que violaria a FK com as movimentações
de estoque e apagaria a auditoria — o usuário é marcado como inativo: o username
é renomeado com um sufixo de data (liberando o cadastro original), a flag
``ativo`` é definida como ``False`` (ocultando-o da listagem) e a senha é
invalidada com uma lápide que impede qualquer login.

O administrador de emergência fixo ('admin') é inalterável: nunca pode ser
desativado por esta via.
"""
from datetime import datetime

from src.domain.exceptions import (
    AdministradorEmergenciaError,
    UsuarioNaoEncontradoError,
)
from src.domain.usuario import SENHA_INATIVO, USERNAME_ADMIN_EMERGENCIA, Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class DeletarUsuario:
    def __init__(self, repositorio: UsuarioRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, usuario_logado: Usuario, username_alvo: str) -> None:
        usuario_logado.garantir_admin()

        if username_alvo == USERNAME_ADMIN_EMERGENCIA:
            raise AdministradorEmergenciaError(
                "O administrador de emergência não pode ser excluído."
            )

        alvo = self._repositorio.buscar_por_username(username_alvo)
        if alvo is None:
            raise UsuarioNaoEncontradoError(f"Usuário '{username_alvo}' não encontrado.")

        data_atual = datetime.now().strftime("%d%m%Y")
        alvo.username = f"{alvo.username}_{data_atual}"
        alvo.ativo = False
        # Lápide: impossibilita login mantendo a linha (auditoria) e a FK íntegra.
        alvo.senha_hash = SENHA_INATIVO

        self._repositorio.atualizar(alvo)
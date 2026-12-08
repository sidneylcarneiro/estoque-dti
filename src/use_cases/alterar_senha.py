"""Caso de uso: usuário altera a própria senha informando a senha atual."""
from typing import Callable

from src.domain.exceptions import SenhaAtualIncorretaError
from src.domain.usuario import Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class AlterarSenha:
    def __init__(
        self,
        repositorio: UsuarioRepositoryInterface,
        gerar_hash_senha: Callable[[str], str],
        verificar_senha: Callable[[str, str], bool],
    ) -> None:
        self._repositorio = repositorio
        self._gerar_hash_senha = gerar_hash_senha
        self._verificar_senha = verificar_senha

    def executar(self, usuario: Usuario, senha_antiga: str, nova_senha: str) -> Usuario:
        if not self._verificar_senha(senha_antiga, usuario.senha_hash):
            raise SenhaAtualIncorretaError("A senha atual informada está incorreta.")

        usuario.alterar_senha_hash(self._gerar_hash_senha(nova_senha))
        return self._repositorio.salvar(usuario)

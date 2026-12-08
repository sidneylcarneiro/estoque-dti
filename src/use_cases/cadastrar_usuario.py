"""Caso de uso: administrador cadastra um usuário com a senha padrão e troca obrigatória."""
from typing import Callable

from src.domain.exceptions import UsuarioJaExisteError
from src.domain.usuario import SENHA_PADRAO, Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class CadastrarUsuario:
    def __init__(
        self,
        repositorio: UsuarioRepositoryInterface,
        gerar_hash_senha: Callable[[str], str],
    ) -> None:
        self._repositorio = repositorio
        self._gerar_hash_senha = gerar_hash_senha

    def executar(
        self,
        usuario_logado: Usuario,
        username: str,
        nome_completo: str,
        is_admin: bool = False,
    ) -> Usuario:
        usuario_logado.garantir_admin()

        if self._repositorio.buscar_por_username(username) is not None:
            raise UsuarioJaExisteError(f"Já existe um usuário com username '{username}'.")

        usuario = Usuario(
            username=username,
            nome_completo=nome_completo,
            senha_hash=self._gerar_hash_senha(SENHA_PADRAO),
            is_admin=is_admin,
            precisa_trocar_senha=True,
        )
        return self._repositorio.salvar(usuario)

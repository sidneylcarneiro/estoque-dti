"""Caso de uso: usuário atualiza os próprios dados de perfil (por enquanto, apenas o nome completo)."""
from src.domain.usuario import Usuario
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class AtualizarPerfilUsuario:
    def __init__(self, repositorio: UsuarioRepositoryInterface) -> None:
        self._repositorio = repositorio

    def executar(self, usuario: Usuario, nome_completo: str) -> Usuario:
        # A validação acontece na entidade, antes de qualquer alteração de estado.
        usuario.alterar_nome_completo(nome_completo)
        return self._repositorio.salvar(usuario)

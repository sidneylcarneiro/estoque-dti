"""Exceções de domínio do Bounded Context Gestão de Insumos."""


class EstoqueInsuficienteError(Exception):
    """Levantada quando a quantidade solicitada excede o saldo disponível."""

    pass


class InsumoNaoEncontradoError(Exception):
    """Levantada quando nenhum insumo corresponde ao código de barras informado."""

    pass


class InsumoJaExisteError(Exception):
    """Levantada ao tentar cadastrar um insumo com código de barras já existente no catálogo."""

    pass


class InsumoComSaldoError(Exception):
    """Levantada ao tentar excluir um insumo que ainda possui saldo em estoque.

    Para preservar a auditabilidade, o item só pode ser excluído (soft delete)
    depois que o estoque for zerado.
    """

    pass


class CredenciaisInvalidasError(Exception):
    """Levantada quando o username não existe ou a senha não confere."""

    pass


class PermissaoNegadaError(Exception):
    """Levantada quando o usuário logado não é administrador para a operação."""

    pass


class SenhaAtualIncorretaError(Exception):
    """Levantada ao tentar alterar a senha informando uma senha antiga incorreta."""

    pass


class UsuarioJaExisteError(Exception):
    """Levantada ao tentar cadastrar um usuário com username já existente."""

    pass


class UsuarioNaoEncontradoError(Exception):
    """Levantada quando nenhum usuário corresponde ao username informado."""

    pass


class AdministradorEmergenciaError(Exception):
    """Levantada ao tentar excluir ou rebaixar o administrador de emergência fixo ('admin')."""

    pass

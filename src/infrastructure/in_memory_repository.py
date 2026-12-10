"""Repositório em memória para Gestão de Insumos.

Usado temporariamente até a conexão com o PostgreSQL. Não persiste dados
entre execuções.
"""
from dataclasses import replace
from datetime import datetime, timezone
from typing import Dict, List, Optional

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao
from src.domain.usuario import Usuario
from src.interfaces.repository import InsumoRepositoryInterface
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


def _sufixo_data() -> str:
    """Sufixo ``DDMMYYYY`` usado no soft delete para liberar o código original."""
    return datetime.now().strftime("%d%m%Y")


class FakeUsuarioRepository(UsuarioRepositoryInterface):
    def __init__(self) -> None:
        self._usuarios: Dict[int, Usuario] = {}
        self._proximo_id = 1

    def salvar(self, usuario: Usuario) -> Usuario:
        if usuario.id is None:
            usuario.id = self._proximo_id
            self._proximo_id += 1
        self._usuarios[usuario.id] = usuario
        return usuario

    def buscar_por_username(self, username: str) -> Optional[Usuario]:
        return next((u for u in self._usuarios.values() if u.username == username), None)

    def buscar_por_id(self, usuario_id: int) -> Optional[Usuario]:
        return self._usuarios.get(usuario_id)

    def listar_todos(self) -> List[Usuario]:
        ativos = [u for u in self._usuarios.values() if u.ativo]
        return sorted(ativos, key=lambda u: u.username)

    def atualizar(self, usuario: Usuario) -> Usuario:
        self._usuarios[usuario.id] = usuario
        return usuario


class FakeInsumoRepository(InsumoRepositoryInterface):
    def __init__(self) -> None:
        self._insumos: Dict[str, Insumo] = {}
        self._movimentacoes: List[Movimentacao] = []

    def salvar(self, insumo: Insumo) -> None:
        self._insumos[insumo.codigo_barras] = insumo

    def buscar_por_codigo_barras(self, codigo_barras: str) -> Optional[Insumo]:
        insumo = self._insumos.get(codigo_barras)
        # Itens inativos (soft delete) não são mais catalogados.
        return insumo if insumo is not None and insumo.ativo else None

    def registrar_movimentacao(self, movimentacao: Movimentacao) -> None:
        self._movimentacoes.append(movimentacao)

    def listar_movimentacoes_por_codigo_barras(self, codigo_barras: str) -> List[Movimentacao]:
        return [m for m in reversed(self._movimentacoes) if m.codigo_barras == codigo_barras]

    def listar_todas_movimentacoes(self) -> List[Movimentacao]:
        movimentacoes = sorted(
            reversed(self._movimentacoes),
            key=lambda m: m.criado_em or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return [replace(m, nome_item=self._nome_do_item(m.codigo_barras)) for m in movimentacoes]

    def _nome_do_item(self, codigo_barras: str) -> Optional[str]:
        insumo = self._insumos.get(codigo_barras)
        return insumo.nome if insumo is not None else None

    def listar_todos(self, busca: Optional[str] = None) -> List[Insumo]:
        insumos = [
            self._insumos[codigo_barras]
            for codigo_barras in sorted(self._insumos)
            if self._insumos[codigo_barras].ativo
        ]
        if not busca:
            return insumos
        termo = busca.lower()
        return [i for i in insumos if termo in i.codigo_barras.lower() or termo in i.nome.lower()]

    def deletar_por_codigo_barras(self, codigo_barras: str) -> None:
        """Soft delete: marca o item como inativo e renomeia o código de barras.

        O sufixo ``_DDMMYYYY`` libera o código original para novos cadastros e o
        histórico de movimentações é preservado, apontando para o novo código.
        """
        insumo = self._insumos.get(codigo_barras)
        if insumo is None:
            return
        novo_codigo = f"{codigo_barras}_{_sufixo_data()}"
        # Garante unicidade mesmo excluindo o mesmo código mais de uma vez no mesmo dia.
        while novo_codigo in self._insumos:
            novo_codigo = f"{novo_codigo}_x"
        insumo.ativo = False
        insumo.codigo_barras = novo_codigo
        del self._insumos[codigo_barras]
        self._insumos[novo_codigo] = insumo
        self._movimentacoes = [
            replace(m, codigo_barras=novo_codigo) if m.codigo_barras == codigo_barras else m
            for m in self._movimentacoes
        ]

    def atualizar(self, insumo: Insumo) -> None:
        self._insumos[insumo.codigo_barras] = insumo

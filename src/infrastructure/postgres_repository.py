"""Adaptador de persistência PostgreSQL para Gestão de Insumos (SQLAlchemy ORM)."""
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Engine,
    ForeignKey,
    Integer,
    String,
    inspect,
    or_,
    select,
    text,
    update,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.domain.usuario import Usuario
from src.interfaces.repository import InsumoRepositoryInterface
from src.interfaces.usuario_repository import UsuarioRepositoryInterface


class Base(DeclarativeBase):
    pass


class InsumoModel(Base):
    __tablename__ = "insumos"

    codigo_barras: Mapped[str] = mapped_column(String(64), primary_key=True)
    nome: Mapped[str] = mapped_column(String(255))
    categoria: Mapped[str] = mapped_column(String(100))
    estoque_minimo: Mapped[int] = mapped_column(Integer)
    saldo: Mapped[int] = mapped_column(Integer, default=0)
    cadastrado_por_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True
    )
    imagem_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Soft delete: itens inativos ficam ocultos do catálogo mas preservam o histórico.
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class MovimentacaoModel(Base):
    __tablename__ = "movimentacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo_barras: Mapped[str] = mapped_column(ForeignKey("insumos.codigo_barras"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    quantidade: Mapped[int] = mapped_column(Integer)
    usuario_id: Mapped[Optional[int]] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    observacoes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    data_recebimento: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    dados_nota: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    # Nulo apenas em movimentações anteriores à coluna; as novas sempre recebem data/hora (UTC).
    criado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


def _adicionar_coluna_se_faltar(engine: Engine, tabela: str, coluna: str, ddl: str) -> None:
    colunas = {c["name"] for c in inspect(engine).get_columns(tabela)}
    if coluna not in colunas:
        with engine.begin() as conexao:
            conexao.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {ddl}"))


def _tem_schema_legado(engine: Engine) -> bool:
    # Schema anterior à renomeação: SKU -> código de barras e motivo -> observações.
    inspetor = inspect(engine)
    colunas_insumos = {c["name"] for c in inspetor.get_columns("insumos")} if inspetor.has_table("insumos") else set()
    colunas_movimentacoes = (
        {c["name"] for c in inspetor.get_columns("movimentacoes")} if inspetor.has_table("movimentacoes") else set()
    )
    return "sku" in colunas_insumos or "sku" in colunas_movimentacoes or "motivo" in colunas_movimentacoes


def criar_schema(engine: Engine) -> None:
    if _tem_schema_legado(engine):
        # Desenvolvimento inicial: o schema legado é descartado e recriado com a nova estrutura.
        MovimentacaoModel.__table__.drop(engine, checkfirst=True)
        InsumoModel.__table__.drop(engine, checkfirst=True)
    Base.metadata.create_all(engine)
    # create_all não altera tabelas existentes: adiciona as colunas novas se faltarem.
    _adicionar_coluna_se_faltar(engine, "movimentacoes", "observacoes", "VARCHAR(255)")
    _adicionar_coluna_se_faltar(engine, "insumos", "imagem_url", "VARCHAR(255)")
    _adicionar_coluna_se_faltar(engine, "movimentacoes", "usuario_id", "INTEGER")
    _adicionar_coluna_se_faltar(engine, "movimentacoes", "criado_em", "TIMESTAMP WITH TIME ZONE")
    _adicionar_coluna_se_faltar(engine, "insumos", "cadastrado_por_id", "INTEGER")
    _adicionar_coluna_se_faltar(engine, "movimentacoes", "data_recebimento", "DATE")
    _adicionar_coluna_se_faltar(engine, "movimentacoes", "dados_nota", "VARCHAR(255)")
    _adicionar_coluna_se_faltar(engine, "usuarios", "ativo", "BOOLEAN")
    _adicionar_coluna_se_faltar(engine, "insumos", "ativo", "BOOLEAN DEFAULT TRUE NOT NULL")


def _para_dominio(modelo: InsumoModel) -> Insumo:
    insumo = Insumo(
        codigo_barras=modelo.codigo_barras,
        nome=modelo.nome,
        categoria=modelo.categoria,
        estoque_minimo=modelo.estoque_minimo,
        cadastrado_por_id=modelo.cadastrado_por_id,
        imagem_url=modelo.imagem_url,
    )
    insumo.saldo = modelo.saldo
    insumo.ativo = modelo.ativo
    return insumo


def _movimentacao_para_dominio(
    modelo: MovimentacaoModel, usuario_nome: Optional[str] = None, nome_item: Optional[str] = None
) -> Movimentacao:
    return Movimentacao(
        codigo_barras=modelo.codigo_barras,
        tipo=TipoMovimentacao(modelo.tipo),
        quantidade=modelo.quantidade,
        usuario_id=modelo.usuario_id,
        observacoes=modelo.observacoes,
        data_recebimento=modelo.data_recebimento,
        dados_nota=modelo.dados_nota,
        criado_em=modelo.criado_em,
        usuario_nome=usuario_nome,
        nome_item=nome_item,
    )


class UsuarioModel(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    nome_completo: Mapped[str] = mapped_column(String(255))
    senha_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    precisa_trocar_senha: Mapped[bool] = mapped_column(Boolean, default=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


def _usuario_para_dominio(modelo: UsuarioModel) -> Usuario:
    return Usuario(
        id=modelo.id,
        username=modelo.username,
        nome_completo=modelo.nome_completo,
        senha_hash=modelo.senha_hash,
        is_admin=modelo.is_admin,
        precisa_trocar_senha=modelo.precisa_trocar_senha,
        ativo=modelo.ativo,
    )


class PostgresUsuarioRepository(UsuarioRepositoryInterface):
    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def salvar(self, usuario: Usuario) -> Usuario:
        with self._session_factory() as sessao:
            modelo = sessao.merge(
                UsuarioModel(
                    id=usuario.id,
                    username=usuario.username,
                    nome_completo=usuario.nome_completo,
                    senha_hash=usuario.senha_hash,
                    is_admin=usuario.is_admin,
                    precisa_trocar_senha=usuario.precisa_trocar_senha,
                    ativo=usuario.ativo,
                )
            )
            sessao.flush()
            usuario.id = modelo.id
            sessao.commit()
        return usuario

    def atualizar(self, usuario: Usuario) -> Usuario:
        with self._session_factory() as sessao:
            sessao.merge(
                UsuarioModel(
                    id=usuario.id,
                    username=usuario.username,
                    nome_completo=usuario.nome_completo,
                    senha_hash=usuario.senha_hash,
                    is_admin=usuario.is_admin,
                    precisa_trocar_senha=usuario.precisa_trocar_senha,
                    ativo=usuario.ativo,
                )
            )
            sessao.commit()
        return usuario

    def buscar_por_username(self, username: str) -> Optional[Usuario]:
        with self._session_factory() as sessao:
            consulta = select(UsuarioModel).where(UsuarioModel.username == username)
            modelo = sessao.scalars(consulta).first()
            return _usuario_para_dominio(modelo) if modelo is not None else None

    def buscar_por_id(self, usuario_id: int) -> Optional[Usuario]:
        with self._session_factory() as sessao:
            modelo = sessao.get(UsuarioModel, usuario_id)
            return _usuario_para_dominio(modelo) if modelo is not None else None

    def listar_todos(self) -> List[Usuario]:
        with self._session_factory() as sessao:
            consulta = (
                select(UsuarioModel)
                .where(UsuarioModel.ativo.is_(True))
                .order_by(UsuarioModel.username)
            )
            return [_usuario_para_dominio(m) for m in sessao.scalars(consulta)]


class PostgresInsumoRepository(InsumoRepositoryInterface):
    def __init__(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def salvar(self, insumo: Insumo) -> None:
        with self._session_factory() as sessao:
            sessao.merge(
                InsumoModel(
                    codigo_barras=insumo.codigo_barras,
                    nome=insumo.nome,
                    categoria=insumo.categoria,
                    estoque_minimo=insumo.estoque_minimo,
                    saldo=insumo.saldo,
                    cadastrado_por_id=insumo.cadastrado_por_id,
                    imagem_url=insumo.imagem_url,
                    ativo=insumo.ativo,
                )
            )
            sessao.commit()

    def buscar_por_codigo_barras(self, codigo_barras: str) -> Optional[Insumo]:
        with self._session_factory() as sessao:
            modelo = sessao.scalars(
                select(InsumoModel).where(
                    InsumoModel.codigo_barras == codigo_barras,
                    InsumoModel.ativo.is_(True),
                )
            ).first()
            return _para_dominio(modelo) if modelo is not None else None

    def registrar_movimentacao(self, movimentacao: Movimentacao) -> None:
        with self._session_factory() as sessao:
            sessao.add(
                MovimentacaoModel(
                    codigo_barras=movimentacao.codigo_barras,
                    tipo=movimentacao.tipo.value,
                    quantidade=movimentacao.quantidade,
                    usuario_id=movimentacao.usuario_id,
                    observacoes=movimentacao.observacoes,
                    data_recebimento=movimentacao.data_recebimento,
                    dados_nota=movimentacao.dados_nota,
                    criado_em=movimentacao.criado_em,
                )
            )
            sessao.commit()

    def listar_movimentacoes_por_codigo_barras(self, codigo_barras: str) -> List[Movimentacao]:
        with self._session_factory() as sessao:
            consulta = (
                select(MovimentacaoModel, UsuarioModel.nome_completo)
                .outerjoin(UsuarioModel, MovimentacaoModel.usuario_id == UsuarioModel.id)
                .where(MovimentacaoModel.codigo_barras == codigo_barras)
                .order_by(MovimentacaoModel.id.desc())
            )
            return [_movimentacao_para_dominio(m, nome) for m, nome in sessao.execute(consulta)]

    def listar_todas_movimentacoes(self) -> List[Movimentacao]:
        with self._session_factory() as sessao:
            consulta = (
                select(MovimentacaoModel, UsuarioModel.nome_completo, InsumoModel.nome)
                .outerjoin(UsuarioModel, MovimentacaoModel.usuario_id == UsuarioModel.id)
                .outerjoin(InsumoModel, MovimentacaoModel.codigo_barras == InsumoModel.codigo_barras)
                .order_by(MovimentacaoModel.criado_em.desc(), MovimentacaoModel.id.desc())
            )
            return [
                _movimentacao_para_dominio(m, usuario_nome=nome, nome_item=item)
                for m, nome, item in sessao.execute(consulta)
            ]

    def listar_todos(self, busca: Optional[str] = None) -> List[Insumo]:
        with self._session_factory() as sessao:
            consulta = (
                select(InsumoModel)
                .where(InsumoModel.ativo.is_(True))
                .order_by(InsumoModel.codigo_barras)
            )
            if busca:
                # autoescape: % e _ digitados pelo usuário são tratados como texto literal.
                consulta = consulta.where(
                    or_(
                        InsumoModel.codigo_barras.icontains(busca, autoescape=True),
                        InsumoModel.nome.icontains(busca, autoescape=True),
                    )
                )
            return [_para_dominio(m) for m in sessao.scalars(consulta)]

    def deletar_por_codigo_barras(self, codigo_barras: str) -> None:
        """Soft delete: marca o insumo como inativo e renomeia o código de barras.

        O histórico de movimentações é preservado: a referência na tabela
        ``movimentacoes`` é atualizada para o novo código, mantendo a FK íntegra
        sem apagar nada.
        """
        with self._session_factory() as sessao:
            novo_codigo = f"{codigo_barras}_{datetime.now().strftime('%d%m%Y')}"
            # Garante unicidade mesmo excluindo o mesmo código mais de uma vez no mesmo dia.
            while sessao.get(InsumoModel, novo_codigo) is not None:
                novo_codigo = f"{novo_codigo}_x"
            sessao.execute(
                update(MovimentacaoModel)
                .where(MovimentacaoModel.codigo_barras == codigo_barras)
                .values(codigo_barras=novo_codigo)
            )
            sessao.execute(
                update(InsumoModel)
                .where(InsumoModel.codigo_barras == codigo_barras)
                .values(codigo_barras=novo_codigo, ativo=False)
            )
            sessao.commit()

    def atualizar(self, insumo: Insumo) -> None:
        # Usa merge (upsert) e nunca delete+add: deletar o insumo antes do re-add
        # violaria a FK movimentacoes.codigo_barras -> insumos.codigo_barras.
        with self._session_factory() as sessao:
            sessao.merge(
                InsumoModel(
                    codigo_barras=insumo.codigo_barras,
                    nome=insumo.nome,
                    categoria=insumo.categoria,
                    estoque_minimo=insumo.estoque_minimo,
                    saldo=insumo.saldo,
                    cadastrado_por_id=insumo.cadastrado_por_id,
                    imagem_url=insumo.imagem_url,
                    ativo=insumo.ativo,
                )
            )
            sessao.commit()

"""Testes do adaptador PostgreSQL de Insumos com rastreabilidade.

Usa SQLite em memória com a mesma camada ORM, como nos demais testes de persistência.
"""
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.domain.insumo import Insumo
from src.domain.movimentacao import Movimentacao, TipoMovimentacao
from src.domain.usuario import Usuario
from src.infrastructure.postgres_repository import (
    PostgresInsumoRepository,
    PostgresUsuarioRepository,
    criar_schema,
)


@pytest.fixture
def engine():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    criar_schema(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def repo(engine) -> PostgresInsumoRepository:
    return PostgresInsumoRepository(sessionmaker(bind=engine))


def test_insumo_persiste_id_de_quem_cadastrou(repo):
    repo.salvar(
        Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1, cadastrado_por_id=3)
    )

    assert repo.buscar_por_codigo_barras("CABO-1").cadastrado_por_id == 3


def test_movimentacao_persiste_id_do_usuario_responsavel(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))

    repo.registrar_movimentacao(
        Movimentacao(
            codigo_barras="CABO-1",
            tipo=TipoMovimentacao.SAIDA,
            quantidade=2,
            usuario_id=5,
            observacoes="Chamado 1",
        )
    )

    [movimentacao] = repo.listar_movimentacoes_por_codigo_barras("CABO-1")
    assert movimentacao.usuario_id == 5
    assert movimentacao.observacoes == "Chamado 1"
    assert movimentacao.tipo == TipoMovimentacao.SAIDA


def test_listar_todas_movimentacoes_traz_nome_do_usuario_e_ordena_pela_mais_recente(engine, repo):
    usuarios = PostgresUsuarioRepository(sessionmaker(bind=engine))
    dono = usuarios.salvar(
        Usuario(
            username="maria",
            nome_completo="Maria Lima",
            senha_hash="$2b$12$" + "a" * 53,
            precisa_trocar_senha=False,
        )
    )
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="PARAF-1", nome="Parafuso", categoria="Fixadores", estoque_minimo=1))
    repo.registrar_movimentacao(
        Movimentacao(
            codigo_barras="CABO-1",
            tipo=TipoMovimentacao.ENTRADA,
            quantidade=1,
            usuario_id=dono.id,
            criado_em=datetime(2024, 1, 1),
        )
    )
    repo.registrar_movimentacao(
        Movimentacao(
            codigo_barras="PARAF-1",
            tipo=TipoMovimentacao.SAIDA,
            quantidade=2,
            criado_em=datetime(2024, 2, 1),
        )
    )

    movimentacoes = repo.listar_todas_movimentacoes()

    assert [m.codigo_barras for m in movimentacoes] == ["PARAF-1", "CABO-1"]
    assert movimentacoes[0].usuario_nome is None
    assert movimentacoes[1].usuario_nome == "Maria Lima"


def test_movimentacao_sem_usuario_devolve_usuario_none(repo):

    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(
        Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=1)
    )

    [movimentacao] = repo.listar_movimentacoes_por_codigo_barras("CABO-1")
    assert movimentacao.usuario_id is None


def test_criar_schema_adiciona_colunas_de_rastreabilidade_em_banco_antigo():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "CREATE TABLE insumos (codigo_barras VARCHAR(64) PRIMARY KEY, nome VARCHAR(255) NOT NULL, "
                "categoria VARCHAR(100) NOT NULL, estoque_minimo INTEGER NOT NULL, saldo INTEGER)"
            )
        )
        conexao.execute(
            text(
                "CREATE TABLE movimentacoes (id INTEGER PRIMARY KEY, codigo_barras VARCHAR(64), "
                "tipo VARCHAR(20), quantidade INTEGER, tecnico VARCHAR(255), observacoes VARCHAR(255))"
            )
        )

    criar_schema(engine)

    colunas_insumos = {c["name"] for c in inspect(engine).get_columns("insumos")}
    colunas_movimentacoes = {c["name"] for c in inspect(engine).get_columns("movimentacoes")}
    assert "cadastrado_por_id" in colunas_insumos
    assert "usuario_id" in colunas_movimentacoes
    assert "criado_em" in colunas_movimentacoes
    engine.dispose()


def test_criar_schema_pode_ser_executado_varias_vezes(engine):
    criar_schema(engine)

    colunas = {c["name"] for c in inspect(engine).get_columns("movimentacoes")}
    assert "usuario_id" in colunas



def test_listar_todos_devolve_insumos_ordenados_por_codigo_barras(repo):
    repo.salvar(Insumo(codigo_barras="B-2", nome="Bucha", categoria="Fixadores", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="A-1", nome="Arruela", categoria="Fixadores", estoque_minimo=1))

    assert [insumo.codigo_barras for insumo in repo.listar_todos()] == ["A-1", "B-2"]


def test_deletar_remove_insumo_e_suas_movimentacoes_sem_afetar_os_outros(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="CABO-2", nome="Cabo 2", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-2", tipo=TipoMovimentacao.ENTRADA, quantidade=2))

    repo.deletar_por_codigo_barras("CABO-1")

    assert repo.buscar_por_codigo_barras("CABO-1") is None
    assert repo.listar_movimentacoes_por_codigo_barras("CABO-1") == []
    assert repo.buscar_por_codigo_barras("CABO-2") is not None
    assert len(repo.listar_movimentacoes_por_codigo_barras("CABO-2")) == 1


def test_historico_devolve_movimentacoes_da_mais_recente_para_a_mais_antiga(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=5))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.SAIDA, quantidade=2))

    historico = repo.listar_movimentacoes_por_codigo_barras("CABO-1")

    assert [(m.tipo, m.quantidade) for m in historico] == [
        (TipoMovimentacao.SAIDA, 2),
        (TipoMovimentacao.ENTRADA, 5),
    ]


def test_historico_inclui_nome_completo_do_usuario_responsavel(repo, engine):
    usuario = PostgresUsuarioRepository(sessionmaker(bind=engine)).salvar(
        Usuario(
            username="joao",
            nome_completo="João Silva",
            senha_hash="$2b$12$" + "a" * 53,
            precisa_trocar_senha=False,
        )
    )
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(
        Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=1, usuario_id=usuario.id)
    )
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.SAIDA, quantidade=1))

    sem_usuario, com_usuario = repo.listar_movimentacoes_por_codigo_barras("CABO-1")

    assert com_usuario.usuario_nome == "João Silva"
    assert sem_usuario.usuario_nome is None


def test_historico_inclui_data_e_hora_do_registro(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=1))

    [movimentacao] = repo.listar_movimentacoes_por_codigo_barras("CABO-1")

    assert isinstance(movimentacao.criado_em, datetime)


def test_listar_todos_filtra_por_codigo_barras_ou_nome_ignorando_caixa(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo de Rede", categoria="Cabos", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="FITA-1", nome="Fita Isolante", categoria="Fitas", estoque_minimo=1))

    assert [i.codigo_barras for i in repo.listar_todos(busca="cabo")] == ["CABO-1"]
    assert [i.codigo_barras for i in repo.listar_todos(busca="ISOLANTE")] == ["FITA-1"]
    assert [i.codigo_barras for i in repo.listar_todos(busca="fita-1")] == ["FITA-1"]
    assert [i.codigo_barras for i in repo.listar_todos()] == ["CABO-1", "FITA-1"]


def test_busca_trata_percentual_e_sublinhado_como_texto_literal(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo de Rede", categoria="Cabos", estoque_minimo=1))

    assert repo.listar_todos(busca="%") == []
    assert repo.listar_todos(busca="_") == []


def test_movimentacao_persiste_dados_fiscais_da_compra(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(
        Movimentacao(
            codigo_barras="CABO-1",
            tipo=TipoMovimentacao.ENTRADA,
            quantidade=3,
            observacoes="Reposição",
            data_recebimento=date(2026, 9, 10),
            dados_nota="NF 9876",
        )
    )

    [movimentacao] = repo.listar_movimentacoes_por_codigo_barras("CABO-1")
    assert movimentacao.data_recebimento == date(2026, 9, 10)
    assert movimentacao.dados_nota == "NF 9876"
    assert movimentacao.observacoes == "Reposição"


def test_listar_todas_movimentacoes_traz_o_nome_do_item(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo de Rede", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=1))

    [movimentacao] = repo.listar_todas_movimentacoes()

    assert movimentacao.nome_item == "Cabo de Rede"


def test_criar_schema_recria_banco_com_sku_e_motivo_descartando_dados_antigos():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "CREATE TABLE insumos (sku VARCHAR(64) PRIMARY KEY, nome VARCHAR(255) NOT NULL, "
                "categoria VARCHAR(100) NOT NULL, estoque_minimo INTEGER NOT NULL, saldo INTEGER)"
            )
        )
        conexao.execute(
            text("INSERT INTO insumos (sku, nome, categoria, estoque_minimo, saldo) VALUES ('ANTIGO-1', 'Antigo', 'Cabos', 1, 2)")
        )
        conexao.execute(
            text(
                "CREATE TABLE movimentacoes (id INTEGER PRIMARY KEY, sku VARCHAR(64), "
                "tipo VARCHAR(20), quantidade INTEGER, motivo VARCHAR(255))"
            )
        )

    criar_schema(engine)

    colunas_insumos = {c["name"] for c in inspect(engine).get_columns("insumos")}
    colunas_movimentacoes = {c["name"] for c in inspect(engine).get_columns("movimentacoes")}
    assert "codigo_barras" in colunas_insumos
    assert "sku" not in colunas_insumos
    assert {"codigo_barras", "observacoes", "data_recebimento", "dados_nota"} <= colunas_movimentacoes
    assert "motivo" not in colunas_movimentacoes
    with engine.connect() as conexao:
        assert conexao.execute(text("SELECT COUNT(*) FROM insumos")).scalar() == 0
    engine.dispose()


def test_criar_schema_adiciona_dados_fiscais_em_banco_sem_essas_colunas():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "CREATE TABLE insumos (codigo_barras VARCHAR(64) PRIMARY KEY, nome VARCHAR(255) NOT NULL, "
                "categoria VARCHAR(100) NOT NULL, estoque_minimo INTEGER NOT NULL, saldo INTEGER, "
                "cadastrado_por_id INTEGER)"
            )
        )
        conexao.execute(
            text(
                "CREATE TABLE movimentacoes (id INTEGER PRIMARY KEY, codigo_barras VARCHAR(64), "
                "tipo VARCHAR(20), quantidade INTEGER, usuario_id INTEGER, observacoes VARCHAR(255), "
                "criado_em TIMESTAMP)"
            )
        )

    criar_schema(engine)

    colunas = {c["name"] for c in inspect(engine).get_columns("movimentacoes")}
    assert {"data_recebimento", "dados_nota"} <= colunas
    engine.dispose()


def test_criar_schema_preserva_dados_quando_o_schema_ja_esta_atual(engine, repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))

    criar_schema(engine)

    assert repo.buscar_por_codigo_barras("CABO-1") is not None


def test_insumo_persiste_url_de_imagem(repo):
    repo.salvar(
        Insumo(
            codigo_barras="CABO-1",
            nome="Cabo",
            categoria="Cabos",
            estoque_minimo=1,
            imagem_url="https://example.com/cabo.jpg",
        )
    )

    assert repo.buscar_por_codigo_barras("CABO-1").imagem_url == "https://example.com/cabo.jpg"


def test_criar_schema_adiciona_coluna_imagem_url_em_banco_sem_essa_coluna():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "CREATE TABLE insumos (codigo_barras VARCHAR(64) PRIMARY KEY, nome VARCHAR(255) NOT NULL, "
                "categoria VARCHAR(100) NOT NULL, estoque_minimo INTEGER NOT NULL, saldo INTEGER, "
                "cadastrado_por_id INTEGER)"
            )
        )

    criar_schema(engine)

    colunas = {c["name"] for c in inspect(engine).get_columns("insumos")}
    assert "imagem_url" in colunas
    engine.dispose()


def test_atualizar_imagem_persiste_no_banco(repo):
    repo.salvar(
        Insumo(
            codigo_barras="CABO-1",
            nome="Cabo",
            categoria="Cabos",
            estoque_minimo=1,
            imagem_url="/uploads/CABO-1-v1.jpg",
        )
    )

    insumo = repo.buscar_por_codigo_barras("CABO-1")
    insumo.imagem_url = "/uploads/CABO-1-v2.jpg"
    repo.atualizar(insumo)

    assert repo.buscar_por_codigo_barras("CABO-1").imagem_url == "/uploads/CABO-1-v2.jpg"


def test_atualizar_imagem_de_insumo_com_movimentacoes_nao_quebra_fk():
    # Reproduz o invariante de FK do Postgres real: o SQLite desativa FK por padrão,
    # então este teste cria um engine isolado com PRAGMA foreign_keys=ON.
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    engine = create_engine("sqlite://", poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _ativa_fk(dbapi_con, _):
        dbapi_con.execute("PRAGMA foreign_keys=ON")

    criar_schema(engine)
    repo = PostgresInsumoRepository(sessionmaker(bind=engine))

    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(
        Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=5)
    )

    insumo = repo.buscar_por_codigo_barras("CABO-1")
    insumo.imagem_url = "/uploads/CABO-1.jpg"
    repo.atualizar(insumo)

    assert repo.buscar_por_codigo_barras("CABO-1").imagem_url == "/uploads/CABO-1.jpg"
    assert len(repo.listar_movimentacoes_por_codigo_barras("CABO-1")) == 1
    engine.dispose()


# ---------- Soft delete (ativo) ----------


def test_insumo_persiste_ativo_true_por_padrao(repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))

    assert repo.buscar_por_codigo_barras("CABO-1").ativo is True


def test_criar_schema_adiciona_coluna_ativo_em_banco_sem_essa_coluna():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conexao:
        conexao.execute(
            text(
                "CREATE TABLE insumos (codigo_barras VARCHAR(64) PRIMARY KEY, nome VARCHAR(255) NOT NULL, "
                "categoria VARCHAR(100) NOT NULL, estoque_minimo INTEGER NOT NULL, saldo INTEGER, "
                "cadastrado_por_id INTEGER, imagem_url VARCHAR(255))"
            )
        )

    criar_schema(engine)

    colunas = {c["name"] for c in inspect(engine).get_columns("insumos")}
    assert "ativo" in colunas
    with engine.connect() as conexao:
        # A coluna nasce com DEFAULT TRUE: itens antigos permanecem ativos após a migração.
        conexao.execute(
            text(
                "INSERT INTO insumos (codigo_barras, nome, categoria, estoque_minimo, saldo) "
                "VALUES ('LEGADO-1', 'Legado', 'Cabos', 1, 0)"
            )
        )
        assert conexao.execute(text("SELECT ativo FROM insumos WHERE codigo_barras = 'LEGADO-1'")).scalar() == 1
    engine.dispose()


def test_buscar_por_codigo_barras_nao_retorna_insumo_inativo(engine, repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.deletar_por_codigo_barras("CABO-1")

    assert repo.buscar_por_codigo_barras("CABO-1") is None


def test_listar_todos_exclui_insumos_inativos(engine, repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="FITA-1", nome="Fita", categoria="Fitas", estoque_minimo=1))
    repo.deletar_por_codigo_barras("CABO-1")

    assert [i.codigo_barras for i in repo.listar_todos()] == ["FITA-1"]


def test_deletar_por_codigo_barras_faz_soft_delete_renomeando_codigo(engine, repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(
        Movimentacao(codigo_barras="CABO-1", tipo=TipoMovimentacao.ENTRADA, quantidade=3)
    )

    repo.deletar_por_codigo_barras("CABO-1")

    with engine.connect() as conexao:
        linha = conexao.execute(
            text("SELECT codigo_barras, ativo FROM insumos WHERE nome = 'Cabo'")
        ).fetchone()
        assert linha is not None
        assert linha[1] == 0  # ativo = False
        assert linha[0].startswith("CABO-1_")
        # O histórico foi re-apontado para o novo código e nada foi apagado.
        assert conexao.execute(text("SELECT COUNT(*) FROM movimentacoes")).scalar() == 1
        assert conexao.execute(
            text("SELECT COUNT(*) FROM movimentacoes WHERE codigo_barras = :codigo"),
            {"codigo": linha[0]},
        ).scalar() == 1


def test_deletar_mesmo_codigo_duas_vezes_no_mesmo_dia_mantem_unicidade(engine, repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo 1", categoria="Cabos", estoque_minimo=1))
    repo.deletar_por_codigo_barras("CABO-1")
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo 2", categoria="Cabos", estoque_minimo=1))

    repo.deletar_por_codigo_barras("CABO-1")

    with engine.connect() as conexao:
        codigos = conexao.execute(text("SELECT codigo_barras FROM insumos ORDER BY codigo_barras")).scalars().all()
        assert len(codigos) == 2
        assert len(set(codigos)) == 2  # sem colisão de chave primária


def test_deletar_preserva_dados_dos_outros_insumos(engine, repo):
    repo.salvar(Insumo(codigo_barras="CABO-1", nome="Cabo 1", categoria="Cabos", estoque_minimo=1))
    repo.salvar(Insumo(codigo_barras="CABO-2", nome="Cabo 2", categoria="Cabos", estoque_minimo=1))
    repo.registrar_movimentacao(Movimentacao(codigo_barras="CABO-2", tipo=TipoMovimentacao.ENTRADA, quantidade=2))

    repo.deletar_por_codigo_barras("CABO-1")

    assert repo.buscar_por_codigo_barras("CABO-1") is None
    assert repo.buscar_por_codigo_barras("CABO-2") is not None
    assert len(repo.listar_movimentacoes_por_codigo_barras("CABO-2")) == 1


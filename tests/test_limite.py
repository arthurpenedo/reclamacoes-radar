import duckdb
import pytest

from reclamacoes_radar import indicators as ind


@pytest.fixture
def con():
    c = duckdb.connect()
    c.execute(
        "CREATE TABLE reclamacoes (nome_fantasia VARCHAR, respondida BOOLEAN, situacao VARCHAR, "
        "nota_do_consumidor DOUBLE, tempo_resposta DOUBLE, problema VARCHAR, segmento_de_mercado VARCHAR)"
    )
    return c


@pytest.mark.parametrize("limite", [-1, "x", None, 2.7, True])
def test_limite_invalido_vira_erro_claro(con, limite):
    for funcao in (ind.ranking_empresas, ind.top_problemas):
        with pytest.raises(ValueError, match="limite precisa ser um inteiro"):
            funcao(con, None, limite)


def test_limite_gigante_nao_estoura(con):
    assert ind.top_problemas(con, None, 10**400) == []
    assert ind.ranking_empresas(con, None, 0) == []


@pytest.mark.parametrize("segmento", [5, ["varejo"], b"varejo", 1.5])
def test_segmento_de_tipo_errado_levanta_typeerror_em_vez_de_lista_vazia(con, segmento):
    for funcao in (ind.ranking_empresas, ind.top_problemas, ind.visao_geral):
        with pytest.raises(TypeError, match="segmento precisa ser str ou None"):
            funcao(con, segmento)


@pytest.mark.parametrize("segmento", [None, 5, ["varejo"]])
def test_comparativo_segmento_exige_str(con, segmento):
    with pytest.raises(TypeError, match="segmento precisa ser str"):
        ind.comparativo_segmento(con, segmento)

import pytest

from reclamacoes_radar.ingest import connect, load_csv


def test_load_csv_arquivo_inexistente_da_erro_claro(tmp_path):
    con = connect()
    with pytest.raises(FileNotFoundError, match="arquivo CSV não encontrado"):
        load_csv(con, tmp_path / "nao_existe.csv")


def test_load_csv_nao_cria_tabela_quando_o_arquivo_falta(tmp_path):
    con = connect()
    with pytest.raises(FileNotFoundError):
        load_csv(con, tmp_path / "nao_existe.csv")
    assert con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'reclamacoes'").fetchone()[0] == 0

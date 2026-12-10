import pytest

from reclamacoes_radar import insights


class ClienteQueNaoDeveSerChamado:
    @property
    def beta(self):
        raise AssertionError("não deveria chamar a API com entrada inválida")


@pytest.mark.parametrize("entrada", ["texto", None, [1, 2], 5])
def test_summarize_recusa_indicadores_que_nao_sao_dict(entrada):
    with pytest.raises(TypeError, match="indicadores precisa ser um dict"):
        insights.summarize(entrada, client=ClienteQueNaoDeveSerChamado())

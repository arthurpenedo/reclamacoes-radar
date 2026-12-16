"""CLI.

    reclamacoes-radar carregar data/amostra_sintetica.csv --db radar.duckdb
    reclamacoes-radar relatorio --db radar.duckdb [--segmento "Bancos, Financeiras e Administradoras de Cartão"]
    reclamacoes-radar resumo --db radar.duckdb [--segmento ...]      # resumo executivo com Claude
    reclamacoes-radar dashboard --db radar.duckdb --saida dashboard.html
"""

import argparse
import json
import sys
from pathlib import Path

import duckdb

from . import __version__
from . import indicators as ind
from .dashboard import render_dashboard
from .ingest import connect, load_csv
from .report import build_report


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="reclamacoes-radar")
    parser.add_argument("--version", action="version", version=f"reclamacoes-radar {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_load = sub.add_parser("carregar", help="carrega um CSV do consumidor.gov.br")
    p_load.add_argument("csv", type=Path)
    p_load.add_argument("--db", type=Path, default=Path("radar.duckdb"))
    p_load.add_argument("--encoding", default="utf-8", help="arquivos oficiais costumam vir em latin-1")

    for name in ("relatorio", "resumo"):
        p = sub.add_parser(name)
        p.add_argument("--db", type=Path, default=Path("radar.duckdb"))
        p.add_argument("--segmento")
        if name == "resumo":
            p.add_argument("--modelo", choices=["claude", "ollama"], default="claude",
                           help="claude (paga, precisa de chave) ou ollama (modelo aberto, grátis)")

    p_dash = sub.add_parser("dashboard", help="gera dashboard HTML com todos os segmentos")
    p_dash.add_argument("--resumo", choices=["ollama"], help="inclui o resumo executivo de cada segmento (modelo aberto)")
    p_dash.add_argument("--db", type=Path, default=Path("radar.duckdb"))
    p_dash.add_argument("--saida", type=Path, default=Path("dashboard.html"))
    p_dash.add_argument("--fonte", help="texto sobre a origem dos dados, exibido no cabeçalho")

    args = parser.parse_args(argv)
    if args.cmd == "carregar" and not args.csv.is_file():
        motivo = "é uma pasta, informe o arquivo CSV" if args.csv.is_dir() else "não encontrado"
        print(f"Arquivo {motivo}: {args.csv}", file=sys.stderr)
        return 2
    if args.cmd != "carregar" and not args.db.is_file():
        print(f"Base não encontrada: {args.db}. Rode `reclamacoes-radar carregar` antes.", file=sys.stderr)
        return 2
    if args.cmd == "dashboard" and args.saida.is_dir():
        print(f"--saida aponta para uma pasta ({args.saida}); informe um arquivo .html.", file=sys.stderr)
        return 2
    if args.cmd == "dashboard" and any(a.is_file() for a in args.saida.parents):
        print(f"--saida passa por um arquivo ({args.saida}); informe um caminho dentro de uma pasta.",
              file=sys.stderr)
        return 2
    if args.cmd == "carregar":
        if args.db.is_dir() or any(a.is_file() for a in args.db.parents):
            print(f"--db precisa ser um arquivo dentro de uma pasta, não {args.db}.", file=sys.stderr)
            return 2
        args.db.parent.mkdir(parents=True, exist_ok=True)  # `--db dados/radar.duckdb` sem a pasta
        try:
            con = connect(args.db)
            total = load_csv(con, args.csv, encoding=args.encoding)
        except (ValueError, OSError, duckdb.Error) as erro:
            print(f"Não consegui carregar {args.csv}: {str(erro).splitlines()[0]}", file=sys.stderr)
            return 2
        print(f"{total} reclamações na base {args.db}")
        return 0
    try:
        con = connect(args.db)
        con.execute("SELECT 1 FROM reclamacoes LIMIT 1")
    except duckdb.Error as erro:  # arquivo que não é DuckDB, ou banco sem a tabela
        print(f"A base {args.db} não serve: {str(erro).splitlines()[0]}. Rode `reclamacoes-radar carregar`.",
              file=sys.stderr)
        return 2
    if args.cmd == "dashboard":
        kwargs = {"fonte": args.fonte} if args.fonte else {}
        if args.resumo:
            kwargs["resumos"] = _resumos_ollama(con)
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(render_dashboard(con, **kwargs), encoding="utf-8")
        print(f"Dashboard salvo em {args.saida}")
    elif args.cmd == "relatorio":
        print(build_report(con, args.segmento))
    else:
        from .insights import summarize, summarize_ollama

        resumir = summarize_ollama if args.modelo == "ollama" else summarize
        print(json.dumps(resumir(_dados(con, args.segmento)).model_dump(), ensure_ascii=False, indent=2))
    return 0


def _dados(con, segmento: str | None) -> dict:
    return {
        "visao_geral": ind.visao_geral(con, segmento),
        "ranking_empresas": ind.ranking_empresas(con, segmento),
        "top_problemas": ind.top_problemas(con, segmento),
    }


def _resumos_ollama(con) -> dict:
    """Um resumo por seção do dashboard. Resumo barrado pela trava vira aviso, nunca número inventado."""
    from .insights import NumerosInventados, summarize_ollama

    resumos = {}
    for key, segmento in [("todos", None), *((f"s{i}", s) for i, s in enumerate(ind.segmentos(con)))]:
        try:
            resumos[key] = summarize_ollama(_dados(con, segmento))
        except NumerosInventados as erro:
            resumos[key] = f"Resumo barrado pela trava de números (citou {', '.join(erro.invented)}, fora dos dados)."
    return resumos


if __name__ == "__main__":
    sys.exit(main())

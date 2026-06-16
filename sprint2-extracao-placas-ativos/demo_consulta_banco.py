#!/usr/bin/env python3
"""Consulta e exibe os dados persistidos no banco SQLite."""

from __future__ import annotations

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from src.banco import BancoAtivos


def imprimir_banco(banco: BancoAtivos) -> None:
    print("=" * 80)
    print("CONSULTA AO BANCO DE DADOS — ativos.db")
    print("=" * 80)

    contagens = banco.contar_registros()
    print("\nContagem de registros por tabela:")
    for tabela, total in contagens.items():
        print(f"  {tabela:20s}: {total}")

    resumo = banco.consultar_resumo()
    if not resumo:
        print("\nNenhum registro encontrado. Execute: python main.py --demo")
        return

    print(f"\nTotal de processamentos: {len(resumo)}\n")

    for item in resumo:
        print("-" * 80)
        print(f"Ativo ID      : {item['ativo_id']}")
        print(f"Tipo          : {item['tipo_ativo']}")
        print(f"Imagem ID     : {item['imagem_id']}")
        print(f"Arquivo       : {item['caminho_original']}")
        print(f"Processada em : {item['data_processamento']}")
        print(f"Confiança OCR : {item['confianca_media']:.2%}" if item["confianca_media"] else "Confiança OCR : N/A")
        texto = item["texto_bruto"] or ""
        print(f"Texto OCR     : {texto[:120]}{'...' if len(texto) > 120 else ''}")

        campos = banco.consultar_campos_por_imagem(item["imagem_id"])
        if campos:
            print("Campos extraídos:")
            for c in campos:
                unidade = f" {c['unidade']}" if c["unidade"] else ""
                print(f"  • {c['tag']:22s} = {c['valor']}{unidade}  ({c['origem_tag']})")
        else:
            print("Campos extraídos: (nenhum)")

    tags_custom = banco.consultar_tags_customizadas()
    if tags_custom:
        print("\n" + "=" * 80)
        print("TAGS CUSTOMIZADAS CADASTRADAS")
        print("=" * 80)
        for t in tags_custom:
            print(
                f"  [{t['tipo_ativo']}] {t['nome_tag']}: {t['padrao_regex']} "
                f"({t.get('descricao') or 'sem descrição'})"
            )

    print("\n" + "=" * 80)
    print(f"Banco: {banco.caminho_db}")
    print("=" * 80)


def main() -> int:
    db_path = BASE_DIR / "database" / "ativos.db"
    if not db_path.exists():
        print(f"Banco não encontrado em {db_path}")
        print("Execute primeiro: python main.py --demo")
        return 1

    banco = BancoAtivos(db_path)
    imprimir_banco(banco)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
Ponto de entrada da aplicação Sprint 2 — Extração de placas de ativos industriais.

Uso:
    python main.py --demo                          # demonstração com CSVs Sprint 1
    python main.py --imagem path.jpg --tipo Motor  # processar imagem real
    python main.py --listar-tipos                  # tipos de ativo suportados
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permite executar a partir da pasta app/
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from src.dicionario_tags import TIPOS_ATIVO_SUPORTADOS, listar_tags_padrao
from src.extrator_campos import TagCustomizada
from src.pipeline import PipelineExtracao


def _parse_tags_customizadas(raw: list[str]) -> list[TagCustomizada]:
    """
    Formato: nome=regex ou nome=regex|unidade
    Exemplo: tag_planta=\\d{3}-[A-Z]-\\d{4}|TAG
    """
    tags: list[TagCustomizada] = []
    for item in raw:
        if "=" not in item:
            raise ValueError(
                f"TAG customizada inválida '{item}'. Use: nome=regex ou nome=regex|unidade"
            )
        nome, resto = item.split("=", 1)
        if "|" in resto:
            padrao, unidade = resto.split("|", 1)
        else:
            padrao, unidade = resto, ""
        tags.append(TagCustomizada(nome=nome.strip(), padrao_regex=padrao.strip(), unidade=unidade.strip()))
    return tags


def _imprimir_resultado(resultado) -> None:
    print("\n" + "=" * 70)
    print(f"Tipo de ativo : {resultado.tipo_ativo}")
    print(f"Imagem        : {resultado.caminho_original}")
    print(f"Processada    : {resultado.caminho_processada or 'N/A'}")
    print(f"Sucesso       : {'Sim' if resultado.sucesso else 'Não'}")
    if resultado.mensagem:
        print(f"Mensagem      : {resultado.mensagem}")
    if resultado.sucesso:
        print(f"Confiança OCR : {resultado.ocr.confianca_media:.2%}")
        print(f"Texto OCR     : {resultado.ocr.texto_bruto[:200]}...")
        print("Campos extraídos:")
        if resultado.campos:
            for campo in resultado.campos:
                unidade = f" {campo.unidade}" if campo.unidade else ""
                print(f"  - {campo.tag}: {campo.valor}{unidade} [{campo.origem}]")
        else:
            print("  (nenhum campo identificado)")
    print("=" * 70)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sprint 2 — Extração de dados técnicos de placas de ativos industriais"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Executa demonstração com CSVs da Sprint 1 (Motor, Bomba, Válvula)",
    )
    parser.add_argument("--imagem", type=str, help="Caminho da imagem da placa")
    parser.add_argument("--tipo", type=str, help="Tipo do ativo (Motor, Bomba, Válvula, ...)")
    parser.add_argument(
        "--tag-custom",
        action="append",
        default=[],
        metavar="NOME=REGEX",
        help="TAG customizada: nome=regex ou nome=regex|unidade (pode repetir)",
    )
    parser.add_argument(
        "--sem-preprocessamento",
        action="store_true",
        help="Pula etapa OpenCV (útil para imagens já tratadas)",
    )
    parser.add_argument(
        "--listar-tipos",
        action="store_true",
        help="Lista tipos de ativo e TAGs padrão",
    )
    parser.add_argument(
        "--tags-de",
        type=str,
        help="Exibe TAGs padrão de um tipo de ativo (use com --listar-tipos)",
    )

    args = parser.parse_args()

    if args.listar_tipos:
        print("Tipos de ativo suportados:")
        for tipo in TIPOS_ATIVO_SUPORTADOS:
            print(f"  - {tipo}")
        if args.tags_de:
            print(f"\nTAGs padrão para '{args.tags_de}':")
            for tag in listar_tags_padrao(args.tags_de):
                print(f"  - {tag}")
        return 0

    pipeline = PipelineExtracao(BASE_DIR)
    print(f"Estratégia OCR selecionada: {PipelineExtracao.ESTRATEGIA_OCR}")
    print(f"Banco de dados: {pipeline.db_path}")

    if args.demo:
        print("\n>>> Modo demonstração — importando dados dos CSVs da Sprint 1...")
        resultados = pipeline.importar_demonstracao_csv()
        for r in resultados:
            _imprimir_resultado(r)
        print(f"\n{len(resultados)} registros importados. Execute demo_consulta_banco.py para ver o banco.")
        return 0

    if args.imagem and args.tipo:
        tags = _parse_tags_customizadas(args.tag_custom)
        caminho = Path(args.imagem)
        if not caminho.is_absolute():
            candidatos = [caminho, BASE_DIR / "data" / "input" / caminho.name, BASE_DIR / caminho]
            for c in candidatos:
                if c.exists():
                    caminho = c
                    break

        resultado = pipeline.processar_imagem(
            caminho_imagem=caminho,
            tipo_ativo=args.tipo,
            tags_customizadas=tags,
            usar_preprocessamento=not args.sem_preprocessamento,
        )
        _imprimir_resultado(resultado)
        return 0 if resultado.sucesso else 1

    parser.print_help()
    print("\nExemplos:")
    print("  python main.py --demo")
    print("  python main.py --imagem data/input/placa.jpg --tipo Motor")
    print('  python main.py --imagem placa.jpg --tipo Bomba --tag-custom "vazao=(\\d+) GPM|GPM"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

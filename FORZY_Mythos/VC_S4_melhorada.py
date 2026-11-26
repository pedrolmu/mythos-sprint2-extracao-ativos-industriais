"""Leitura de placas e comparação reproduzível das três versões da Sprint 4."""

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path

import VC_S4_analise as anterior
from experimentar import extract
from geometry_extract import extract_table


RAIZ = Path(__file__).resolve().parent
VERSOES = ("original", "associado", "refinado")


def refinar(linhas, boxes, original=None):
    original = anterior.extrair_campos(linhas) if original is None else original
    associado = anterior.extrair_campos_associados(linhas, original)
    refinado = extract(linhas, associado)
    for campo, valor in extract_table(linhas, boxes).items():
        # Só substitui uma leitura explícita quando a tabela a completa.
        atual = refinado.get(campo)
        if associado[campo] is None or (atual is not None and valor.startswith(atual + "/")):
            refinado[campo] = valor
    return original, associado, refinado


def validar(saida):
    dados = RAIZ / "validacao_executada"
    geometria = json.loads((dados / "geometry.json").read_text(encoding="utf-8"))
    leituras = {r["imagem"]: r for r in json.loads((dados / "leituras.json").read_text(encoding="utf-8"))
                if r["versao"] == "original"}
    referencia = {r["imagem"]: r for r in csv.DictReader((dados / "referencia.csv").open(encoding="utf-8"))}
    contagens = {v: Counter() for v in VERSOES}
    por_campo = {(v, c): Counter() for v in VERSOES for c in anterior.CAMPOS}
    detalhes, previsoes = [], []
    for placa in geometria:
        nome, linhas, boxes = placa["imagem"], placa["linhas_ocr"], placa["boxes"]
        if linhas != leituras[nome]["linhas_ocr"]:
            raise ValueError(f"OCR diferente da leitura original: {nome}")
        resultados = refinar(linhas, boxes, leituras[nome]["campos"])
        for versao, campos in zip(VERSOES, resultados, strict=True):
            previsoes.append({"imagem": nome, "versao": versao, "campos": campos})
            for campo in anterior.CAMPOS:
                esperado, previsto = referencia[nome][campo] or None, campos[campo]
                _, status = anterior.avaliar_campo(campo, esperado, previsto, " ".join(linhas))
                linha = {"imagem": nome, "versao": versao, "campo": campo,
                         "esperado": esperado, "previsto": previsto, "status": status}
                detalhes.append(linha)
                if status in ("correto", "incorreto", "omitido"):
                    contagens[versao][status] += 1
                    por_campo[(versao, campo)][status] += 1
    saida.mkdir(parents=True, exist_ok=True)
    with (saida / "comparacao_por_campo.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=detalhes[0].keys())
        writer.writeheader()
        writer.writerows(detalhes)
    (saida / "previsoes.json").write_text(json.dumps(previsoes, indent=2, ensure_ascii=False), encoding="utf-8")
    resumo = []
    for versao, c in contagens.items():
        n = sum(c.values())
        resumo.append({"versao": versao, "avaliados": n, "corretos": c["correto"],
                       "incorretos": c["incorreto"], "omitidos": c["omitido"],
                       "acuracia_pct": round(100 * c["correto"] / n, 2)})
    with (saida / "resumo.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=resumo[0].keys())
        writer.writeheader()
        writer.writerows(resumo)
    with (saida / "resumo_por_campo.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=("versao", "campo", "avaliados", "corretos"))
        writer.writeheader()
        for (versao, campo), c in por_campo.items():
            writer.writerow({"versao": versao, "campo": campo, "avaliados": sum(c.values()),
                             "corretos": c["correto"]})
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 3), layout="constrained")
    bars = ax.bar(["Original", "Associação", "Refinado"],
                  [r["acuracia_pct"] for r in resumo], color=["#596b83", "#42968b", "#12645f"])
    ax.bar_label(bars, labels=[f'{r["corretos"]}/{r["avaliados"]}' for r in resumo], padding=4)
    ax.set_ylim(0, 75)
    ax.set_ylabel("Acertos estritos (%)")
    ax.set_title("Mesmo OCR, três regras de extração")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(saida / "comparacao.png", dpi=160)
    plt.close(fig)
    print(*resumo, sep="\n")
    return resumo


def ler_imagem(caminho, cache):
    os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str((RAIZ / ".paddlex_cache").resolve()))
    motor, _ = anterior.carregar_motor(cache)
    resposta = next(iter(motor.predict(str(caminho))), None)
    if resposta is None:
        raise ValueError("O OCR não retornou uma leitura.")
    dados = resposta.json["res"]
    linhas = [str(v) for v in dados["rec_texts"]]
    boxes = [list(map(int, box)) for box in dados["rec_boxes"]]
    return {"imagem": caminho.name, "linhas_ocr": linhas,
            "campos": dict(zip(VERSOES, refinar(linhas, boxes), strict=True))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validar", action="store_true", help="Compara as 30 leituras já registradas")
    parser.add_argument("--imagem", type=Path, help="Lê uma placa JPEG ou PNG")
    parser.add_argument("--cache", type=Path, default=RAIZ / ".cache_vc_s4")
    parser.add_argument("--saida", type=Path, default=RAIZ / "resultado_refinado")
    args = parser.parse_args()
    if not (args.validar or args.imagem):
        parser.error("Informe --validar ou --imagem.")
    if args.validar:
        validar(args.saida)
    if args.imagem:
        args.saida.mkdir(parents=True, exist_ok=True)
        resultado = ler_imagem(args.imagem, args.cache)
        (args.saida / "imagem_propria.json").write_text(
            json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(resultado["campos"]["refinado"], ensure_ascii=False, indent=2))

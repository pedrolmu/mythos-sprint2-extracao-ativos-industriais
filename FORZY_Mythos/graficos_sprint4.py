"""Gráficos da validação da Sprint 4 de Visão da FORZY."""

import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


AZUL_ESCURO = "#203554"
AZUL = "#4C78A8"
LARANJA = "#D97940"
CINZA = "#657385"
FUNDO = "#FAFBFD"


def fonte(tamanho, negrito=False):
    nomes = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if negrito else
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrito else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for nome in nomes:
        if Path(nome).exists():
            return ImageFont.truetype(nome, tamanho)
    return ImageFont.load_default(size=tamanho)


def salvar(imagem, caminho):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    imagem.save(caminho, format="PNG")
    return caminho


def gerar(resumo_csv, campos_csv, pasta):
    pasta = Path(pasta)
    with open(resumo_csv, encoding="utf-8", newline="") as arquivo:
        resumo = {r["versao"]: r for r in csv.DictReader(arquivo)}
    with open(campos_csv, encoding="utf-8", newline="") as arquivo:
        dados = list(csv.DictReader(arquivo))
    versoes = [("original", "Original", CINZA),
               ("associado", "Associação", AZUL),
               ("refinado", "Refinado", LARANJA)]

    im = Image.new("RGB", (1500, 710), FUNDO)
    d = ImageDraw.Draw(im)
    d.text((90, 52), "Evolução da leitura das placas", font=fonte(42, True), fill=AZUL_ESCURO)
    d.text((90, 112), "Mesmo OCR e as mesmas 30 imagens nas três versões", font=fonte(25), fill=CINZA)
    x0, largura = 300, 970
    for i, (chave, rotulo, cor) in enumerate(versoes):
        y = 212 + i * 150
        acertos = int(resumo[chave]["corretos"])
        total = int(resumo[chave]["avaliados"])
        pct = 100 * acertos / total
        d.text((90, y + 16), rotulo, font=fonte(30, True), fill=AZUL_ESCURO)
        d.rounded_rectangle((x0, y, x0 + largura, y + 66), radius=12, fill="#E9EDF2")
        d.rounded_rectangle((x0, y, x0 + largura * pct / 100, y + 66), radius=12, fill=cor)
        d.text((x0 + largura + 20, y - 1), f"{pct:.2f}%".replace(".", ","),
               font=fonte(30, True), fill=AZUL_ESCURO)
        d.text((x0, y + 77), f"{acertos} de {total} campos corretos", font=fonte(23), fill=CINZA)
    d.text((90, 649), "Acurácia estrita por campo; regras ajustadas neste próprio lote.",
           font=fonte(21), fill=CINZA)
    primeiro = salvar(im, pasta / "evolucao_sprint4.png")

    por_campo = {}
    for linha in dados:
        por_campo.setdefault(linha["campo"], {})[linha["versao"]] = linha
    nomes = {"fabricante": "Fabricante", "modelo": "Modelo", "hp": "Potência (HP)",
             "kw": "Potência (kW)", "rpm": "Rotação", "tensao": "Tensão",
             "corrente": "Corrente", "frequencia": "Frequência"}
    im = Image.new("RGB", (1500, 990), FUNDO)
    d = ImageDraw.Draw(im)
    d.text((90, 42), "Acertos por campo", font=fonte(42, True), fill=AZUL_ESCURO)
    d.text((90, 103), "Valores corretos / campos avaliáveis em cada categoria",
           font=fonte(24), fill=CINZA)
    for idx, (chave, rotulo, cor) in enumerate(versoes):
        x = 650 + idx * 245
        d.ellipse((x, 169, x + 22, 191), fill=cor)
        d.text((x + 32, 164), rotulo, font=fonte(22), fill=AZUL_ESCURO)
    largura = 680
    for marca in (0, 25, 50, 75, 100):
        x = 445 + largura * marca / 100
        d.text((x - 20, 889), f"{marca}%", font=fonte(18), fill=CINZA)
    for i, (campo, valores) in enumerate(por_campo.items()):
        y = 235 + i * 84
        total = int(valores["original"]["avaliados"])
        d.text((90, y + 9), nomes.get(campo, campo), font=fonte(25, True), fill=AZUL_ESCURO)
        d.line((445, y + 30, 445 + largura, y + 30), fill="#DFE5EB", width=5)
        for indice, (chave, _, cor) in enumerate(versoes):
            acertos = int(valores[chave]["corretos"])
            x = 445 + largura * acertos / total
            centro_y = y + 17 + indice * 13
            d.ellipse((x - 8, centro_y - 8, x + 8, centro_y + 8), fill=cor)
        refinado = int(valores["refinado"]["corretos"])
        d.text((1170, y + 5), f"{refinado}/{total}", font=fonte(26, True), fill=AZUL_ESCURO)
    d.text((90, 936), "Cada campo tem seu próprio total de valores avaliáveis.",
           font=fonte(21), fill=CINZA)
    segundo = salvar(im, pasta / "campos_sprint4.png")
    return primeiro, segundo


if __name__ == "__main__":
    origem = Path(__file__).resolve().parent / "validacao_refinada"
    gerar(origem / "resumo.csv", origem / "resumo_por_campo.csv", origem)

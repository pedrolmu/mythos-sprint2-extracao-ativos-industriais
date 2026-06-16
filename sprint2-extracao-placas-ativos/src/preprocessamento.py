"""Pré-processamento de imagens de placas com OpenCV."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


class ErroPreprocessamento(Exception):
    """Erro ao carregar ou processar imagem."""


def preprocessar_imagem(
    caminho_entrada: str | Path,
    caminho_saida: str | Path | None = None,
    escala: float = 2.0,
) -> np.ndarray:
    """
    Aplica o pipeline de pré-processamento validado na Sprint 1:
    redimensionamento, escala de cinza, CLAHE e redução de ruído.
    """
    caminho_entrada = Path(caminho_entrada)
    img = cv2.imread(str(caminho_entrada))

    if img is None:
        raise ErroPreprocessamento(f"Não foi possível carregar a imagem: {caminho_entrada}")

    img = cv2.resize(img, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)
    gray = cv2.fastNlMeansDenoising(gray, None, 20, 7, 21)

    if caminho_saida is not None:
        caminho_saida = Path(caminho_saida)
        caminho_saida.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(caminho_saida), gray)

    return gray


def preprocessar_lote(
    pasta_entrada: str | Path,
    pasta_saida: str | Path,
    limite: int | None = None,
) -> list[Path]:
    """Processa todas as imagens de uma pasta e retorna os caminhos gerados."""
    pasta_entrada = Path(pasta_entrada)
    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    extensoes = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
    arquivos = sorted(
        p for p in pasta_entrada.iterdir() if p.suffix.lower() in extensoes
    )
    if limite:
        arquivos = arquivos[:limite]

    processados: list[Path] = []
    for arquivo in arquivos:
        destino = pasta_saida / arquivo.name
        preprocessar_imagem(arquivo, destino)
        processados.append(destino)

    return processados

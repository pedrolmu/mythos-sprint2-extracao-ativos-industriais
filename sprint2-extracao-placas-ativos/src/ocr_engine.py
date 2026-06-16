"""Motor OCR com EasyOCR — estratégia selecionada na Sprint 2."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import numpy as np


class ErroOCR(Exception):
    """Texto não detectado ou falha no reconhecimento."""


@dataclass
class ResultadoOCR:
    """Resultado consolidado do OCR em uma imagem."""

    texto_bruto: str
    confianca_media: float
    detalhes: List[dict]


class OCREngine:
    """Encapsula o EasyOCR com inicialização lazy (evita download em import)."""

    def __init__(self, idiomas: Optional[List[str]] = None, usar_gpu: bool = False):
        self.idiomas = idiomas or ["en"]
        self.usar_gpu = usar_gpu
        self._reader = None

    def _obter_reader(self):
        if self._reader is None:
            import easyocr

            self._reader = easyocr.Reader(self.idiomas, gpu=self.usar_gpu)
        return self._reader

    def ler_imagem(self, caminho: str | Path | np.ndarray) -> ResultadoOCR:
        """Executa OCR e retorna texto consolidado com confiança média."""
        reader = self._obter_reader()

        try:
            if isinstance(caminho, (str, Path)):
                if not Path(caminho).exists():
                    raise ErroOCR(f"Imagem não encontrada: {caminho}")
                resultados = reader.readtext(str(caminho))
            else:
                resultados = reader.readtext(caminho)
        except ErroOCR:
            raise
        except Exception as exc:
            raise ErroOCR(f"Falha ao executar OCR: {exc}") from exc

        if not resultados:
            raise ErroOCR("OCR não encontrou texto na imagem.")

        textos: List[str] = []
        confidencias: List[float] = []
        detalhes: List[dict] = []

        for _, texto, confianca in resultados:
            texto_limpo = str(texto).strip()
            if not texto_limpo:
                continue
            textos.append(texto_limpo)
            confidencias.append(float(confianca))
            detalhes.append({"texto": texto_limpo, "confianca": float(confianca)})

        if not textos:
            raise ErroOCR("OCR retornou apenas textos vazios.")

        texto_bruto = " ".join(textos)
        confianca_media = sum(confidencias) / len(confidencias)

        return ResultadoOCR(
            texto_bruto=texto_bruto,
            confianca_media=confianca_media,
            detalhes=detalhes,
        )

    def ler_texto_de_csv(
        self,
        nome_imagem: str,
        registros: List[dict],
    ) -> ResultadoOCR:
        """
        Reconstrói resultado OCR a partir dos CSVs da Sprint 1
        (modo demonstração sem imagens locais).
        """
        linhas = [r for r in registros if r.get("imagem") == nome_imagem]
        if not linhas:
            raise ErroOCR(f"Nenhum registro OCR para a imagem: {nome_imagem}")

        detalhes = []
        textos = []
        confidencias = []

        for linha in linhas:
            texto = str(linha.get("texto_detectado", "")).strip()
            if not texto or texto.lower() == "nan":
                continue
            conf = float(linha.get("confianca", 0.0))
            textos.append(texto)
            confidencias.append(conf)
            detalhes.append({"texto": texto, "confianca": conf})

        if not textos:
            raise ErroOCR(f"OCR sem texto útil para: {nome_imagem}")

        return ResultadoOCR(
            texto_bruto=" ".join(textos),
            confianca_media=sum(confidencias) / len(confidencias),
            detalhes=detalhes,
        )

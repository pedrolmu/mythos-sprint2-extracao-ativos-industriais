"""Pipeline integrado: pré-processamento, OCR, extração e persistência."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .banco import BancoAtivos
from .dicionario_tags import normalizar_tipo_ativo
from .extrator_campos import CampoExtraido, TagCustomizada, extrair_campos
from .ocr_engine import ErroOCR, OCREngine, ResultadoOCR
from .preprocessamento import ErroPreprocessamento, preprocessar_imagem


@dataclass
class ResultadoPipeline:
    """Resultado completo do processamento de uma placa."""

    ativo_id: int
    imagem_id: int
    tipo_ativo: str
    caminho_original: str
    caminho_processada: Optional[str]
    ocr: ResultadoOCR
    campos: List[CampoExtraido]
    sucesso: bool
    mensagem: str = ""


class PipelineExtracao:
    """
    Orquestra o fluxo Sprint 2:
    1. Pré-processamento OpenCV
    2. OCR EasyOCR
    3. Extração estruturada por TAGs
    4. Gravação SQLite + exportação CSV
    """

    ESTRATEGIA_OCR = "EasyOCR + pré-processamento OpenCV (CLAHE + denoise)"
    DADOS_EXTRAIDOS_COLUNAS = [
        "imagem",
        "texto_completo_ocr",
        "tag",
        "valor",
        "unidade",
        "origem_tag",
    ]

    def __init__(
        self,
        base_dir: str | Path,
        banco: Optional[BancoAtivos] = None,
        ocr_engine: Optional[OCREngine] = None,
    ):
        self.base_dir = Path(base_dir)
        self.data_dir = self.base_dir / "data"
        self.input_dir = self.data_dir / "input"
        self.output_dir = self.data_dir / "output"
        self.db_path = self.base_dir / "database" / "ativos.db"

        self.input_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.banco = banco or BancoAtivos(self.db_path)
        self.ocr = ocr_engine or OCREngine()

    def processar_imagem(
        self,
        caminho_imagem: str | Path,
        tipo_ativo: str,
        tags_customizadas: Optional[List[TagCustomizada]] = None,
        usar_preprocessamento: bool = True,
    ) -> ResultadoPipeline:
        """Processa uma imagem e persiste resultados no banco."""
        caminho_imagem = Path(caminho_imagem)
        tipo = normalizar_tipo_ativo(tipo_ativo)
        tags_customizadas = tags_customizadas or []

        ativo_id = self.banco.registrar_ativo(tipo)
        self.banco.registrar_tags_customizadas(ativo_id, tags_customizadas)

        caminho_processada: Optional[Path] = None
        imagem_ocr: str | Path = caminho_imagem

        try:
            if usar_preprocessamento:
                caminho_processada = self.output_dir / caminho_imagem.name
                preprocessar_imagem(caminho_imagem, caminho_processada)
                imagem_ocr = caminho_processada

            resultado_ocr = self.ocr.ler_imagem(imagem_ocr)
            campos = extrair_campos(
                resultado_ocr.texto_bruto,
                tipo,
                tags_customizadas,
            )

            imagem_id = self.banco.registrar_processamento(
                ativo_id=ativo_id,
                caminho_original=str(caminho_imagem),
                caminho_processada=str(caminho_processada) if caminho_processada else None,
                texto_bruto=resultado_ocr.texto_bruto,
                confianca_media=resultado_ocr.confianca_media,
                campos=campos,
            )

            self._exportar_csv_incremental(
                caminho_imagem.name,
                resultado_ocr,
                campos,
            )

            return ResultadoPipeline(
                ativo_id=ativo_id,
                imagem_id=imagem_id,
                tipo_ativo=tipo,
                caminho_original=str(caminho_imagem),
                caminho_processada=str(caminho_processada) if caminho_processada else None,
                ocr=resultado_ocr,
                campos=campos,
                sucesso=True,
            )

        except (ErroPreprocessamento, ErroOCR) as exc:
            imagem_id = self.banco.registrar_processamento(
                ativo_id=ativo_id,
                caminho_original=str(caminho_imagem),
                caminho_processada=str(caminho_processada) if caminho_processada else None,
                texto_bruto="",
                confianca_media=0.0,
                campos=[],
            )
            return ResultadoPipeline(
                ativo_id=ativo_id,
                imagem_id=imagem_id,
                tipo_ativo=tipo,
                caminho_original=str(caminho_imagem),
                caminho_processada=str(caminho_processada) if caminho_processada else None,
                ocr=ResultadoOCR("", 0.0, []),
                campos=[],
                sucesso=False,
                mensagem=str(exc),
            )

    def importar_demonstracao_csv(
        self,
        exemplos: Optional[List[dict]] = None,
    ) -> List[ResultadoPipeline]:
        """
        Carrega dados da Sprint 1 (CSVs) para demonstrar extração e banco
        quando não há imagens novas disponíveis.
        """
        ocr_csv = self.data_dir / "ocr_resultados.csv"
        if not ocr_csv.exists():
            raise FileNotFoundError(f"CSV não encontrado: {ocr_csv}")

        registros_ocr = self._ler_csv(ocr_csv)

        if exemplos is None:
            exemplos = [
                {
                    "imagem": "valid_0867-02-05-050-030-040-030_MR_2_jpg.rf.14b257c7f81b4284366734d0621e9583_0.jpg",
                    "tipo_ativo": "Motor",
                    "tags_customizadas": [
                        TagCustomizada(
                            nome="tag_planta",
                            padrao_regex=r"(\d{3}-[A-Z]-\d{4})",
                            unidade="",
                            descricao="TAG de identificação na planta",
                        )
                    ],
                },
                {
                    "imagem": "valid_0867-02-07-030-010-030_MR_1_jpg.rf.b14744e0ab778978f1e549ce2bf69b0a_0.jpg",
                    "tipo_ativo": "Bomba",
                    "tags_customizadas": [
                        TagCustomizada(
                            nome="identificacao_bomba",
                            padrao_regex=r"(PUMP\s*NO\.?\s*\d+)",
                            unidade="",
                            descricao="Número da bomba na instalação",
                        )
                    ],
                },
                {
                    "imagem": "train_0867-02-93-060-160-015-020_FCV_26_FCV_8552_2_jpg.rf.f0d2bb066250061e036a19d91f22426f_0.jpg",
                    "tipo_ativo": "Válvula",
                    "tags_customizadas": [],
                },
            ]

        resultados: List[ResultadoPipeline] = []

        for exemplo in exemplos:
            nome = exemplo["imagem"]
            tipo = normalizar_tipo_ativo(exemplo["tipo_ativo"])
            tags = exemplo.get("tags_customizadas", [])

            ativo_id = self.banco.registrar_ativo(tipo)
            self.banco.registrar_tags_customizadas(ativo_id, tags)

            try:
                resultado_ocr = self.ocr.ler_texto_de_csv(nome, registros_ocr)
                campos = extrair_campos(resultado_ocr.texto_bruto, tipo, tags)

                imagem_id = self.banco.registrar_processamento(
                    ativo_id=ativo_id,
                    caminho_original=f"csv://{nome}",
                    caminho_processada=None,
                    texto_bruto=resultado_ocr.texto_bruto,
                    confianca_media=resultado_ocr.confianca_media,
                    campos=campos,
                )

                resultados.append(
                    ResultadoPipeline(
                        ativo_id=ativo_id,
                        imagem_id=imagem_id,
                        tipo_ativo=tipo,
                        caminho_original=f"csv://{nome}",
                        caminho_processada=None,
                        ocr=resultado_ocr,
                        campos=campos,
                        sucesso=True,
                    )
                )
            except ErroOCR as exc:
                imagem_id = self.banco.registrar_processamento(
                    ativo_id=ativo_id,
                    caminho_original=f"csv://{nome}",
                    caminho_processada=None,
                    texto_bruto="",
                    confianca_media=0.0,
                    campos=[],
                )
                resultados.append(
                    ResultadoPipeline(
                        ativo_id=ativo_id,
                        imagem_id=imagem_id,
                        tipo_ativo=tipo,
                        caminho_original=f"csv://{nome}",
                        caminho_processada=None,
                        ocr=ResultadoOCR("", 0.0, []),
                        campos=[],
                        sucesso=False,
                        mensagem=str(exc),
                    )
                )

        return resultados

    def _exportar_csv_incremental(
        self,
        nome_imagem: str,
        ocr: ResultadoOCR,
        campos: List[CampoExtraido],
    ) -> None:
        """Atualiza CSVs de saída: OCR detalhado e campos extraídos em formato longo."""
        ocr_path = self.data_dir / "ocr_resultados.csv"
        dados_path = self.data_dir / "dados_extraidos.csv"

        ocr_existe = ocr_path.exists()
        with ocr_path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["imagem", "texto_detectado", "confianca"])
            if not ocr_existe:
                writer.writeheader()
            for det in ocr.detalhes:
                writer.writerow(
                    {
                        "imagem": nome_imagem,
                        "texto_detectado": det["texto"],
                        "confianca": det["confianca"],
                    }
                )

        if not campos:
            return

        dados_existe = dados_path.exists()
        with dados_path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.DADOS_EXTRAIDOS_COLUNAS)
            if not dados_existe:
                writer.writeheader()
            for campo in campos:
                writer.writerow(
                    {
                        "imagem": nome_imagem,
                        "texto_completo_ocr": ocr.texto_bruto,
                        "tag": campo.tag,
                        "valor": campo.valor,
                        "unidade": campo.unidade,
                        "origem_tag": campo.origem,
                    }
                )

    @staticmethod
    def _ler_csv(caminho: Path) -> List[dict]:
        with caminho.open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

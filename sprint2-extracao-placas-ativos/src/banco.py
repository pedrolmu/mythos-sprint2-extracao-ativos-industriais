"""Persistência SQLite para o pipeline de extração de placas."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from .extrator_campos import CampoExtraido, TagCustomizada


class BancoAtivos:
    """Gerencia conexão e operações no banco SQLite."""

    def __init__(self, caminho_db: str | Path):
        self.caminho_db = Path(caminho_db)
        self.caminho_db.parent.mkdir(parents=True, exist_ok=True)
        self._inicializar_schema()

    @contextmanager
    def conexao(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.caminho_db)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _inicializar_schema(self) -> None:
        with self.conexao() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS ativos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tipo_ativo TEXT NOT NULL,
                    data_cadastro TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS imagens_placas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ativo_id INTEGER NOT NULL,
                    caminho_original TEXT NOT NULL,
                    caminho_processada TEXT,
                    data_processamento TEXT NOT NULL,
                    FOREIGN KEY (ativo_id) REFERENCES ativos(id)
                );

                CREATE TABLE IF NOT EXISTS ocr_resultados (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    imagem_id INTEGER NOT NULL,
                    texto_bruto TEXT,
                    confianca_media REAL,
                    data_processamento TEXT NOT NULL,
                    FOREIGN KEY (imagem_id) REFERENCES imagens_placas(id)
                );

                CREATE TABLE IF NOT EXISTS dados_extraidos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    imagem_id INTEGER NOT NULL,
                    tag TEXT NOT NULL,
                    valor TEXT,
                    unidade TEXT,
                    origem_tag TEXT NOT NULL,
                    data_processamento TEXT NOT NULL,
                    FOREIGN KEY (imagem_id) REFERENCES imagens_placas(id)
                );

                CREATE TABLE IF NOT EXISTS tags_customizadas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ativo_id INTEGER NOT NULL,
                    nome_tag TEXT NOT NULL,
                    padrao_regex TEXT,
                    unidade TEXT,
                    descricao TEXT,
                    data_cadastro TEXT NOT NULL,
                    FOREIGN KEY (ativo_id) REFERENCES ativos(id)
                );
                """
            )

    @staticmethod
    def _agora() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def registrar_ativo(self, tipo_ativo: str) -> int:
        with self.conexao() as conn:
            cur = conn.execute(
                "INSERT INTO ativos (tipo_ativo, data_cadastro) VALUES (?, ?)",
                (tipo_ativo, self._agora()),
            )
            return int(cur.lastrowid)

    def registrar_tags_customizadas(
        self,
        ativo_id: int,
        tags: List[TagCustomizada],
    ) -> None:
        if not tags:
            return
        with self.conexao() as conn:
            for tag in tags:
                conn.execute(
                    """
                    INSERT INTO tags_customizadas
                    (ativo_id, nome_tag, padrao_regex, unidade, descricao, data_cadastro)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ativo_id,
                        tag.nome,
                        tag.padrao_regex,
                        tag.unidade,
                        tag.descricao,
                        self._agora(),
                    ),
                )

    def registrar_processamento(
        self,
        ativo_id: int,
        caminho_original: str,
        caminho_processada: Optional[str],
        texto_bruto: str,
        confianca_media: float,
        campos: List[CampoExtraido],
    ) -> int:
        agora = self._agora()
        with self.conexao() as conn:
            cur_img = conn.execute(
                """
                INSERT INTO imagens_placas
                (ativo_id, caminho_original, caminho_processada, data_processamento)
                VALUES (?, ?, ?, ?)
                """,
                (ativo_id, caminho_original, caminho_processada, agora),
            )
            imagem_id = int(cur_img.lastrowid)

            conn.execute(
                """
                INSERT INTO ocr_resultados
                (imagem_id, texto_bruto, confianca_media, data_processamento)
                VALUES (?, ?, ?, ?)
                """,
                (imagem_id, texto_bruto, confianca_media, agora),
            )

            for campo in campos:
                conn.execute(
                    """
                    INSERT INTO dados_extraidos
                    (imagem_id, tag, valor, unidade, origem_tag, data_processamento)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        imagem_id,
                        campo.tag,
                        campo.valor,
                        campo.unidade,
                        campo.origem,
                        agora,
                    ),
                )

            return imagem_id

    def consultar_resumo(self) -> List[Dict[str, Any]]:
        """Retorna visão consolidada dos registros no banco."""
        query = """
            SELECT
                a.id AS ativo_id,
                a.tipo_ativo,
                a.data_cadastro,
                i.id AS imagem_id,
                i.caminho_original,
                i.caminho_processada,
                i.data_processamento,
                o.texto_bruto,
                o.confianca_media
            FROM ativos a
            JOIN imagens_placas i ON i.ativo_id = a.id
            LEFT JOIN ocr_resultados o ON o.imagem_id = i.id
            ORDER BY a.id, i.id
        """
        with self.conexao() as conn:
            rows = conn.execute(query).fetchall()
            return [dict(row) for row in rows]

    def consultar_campos_por_imagem(self, imagem_id: int) -> List[Dict[str, Any]]:
        with self.conexao() as conn:
            rows = conn.execute(
                """
                SELECT tag, valor, unidade, origem_tag, data_processamento
                FROM dados_extraidos
                WHERE imagem_id = ?
                ORDER BY tag
                """,
                (imagem_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def consultar_tags_customizadas(self) -> List[Dict[str, Any]]:
        with self.conexao() as conn:
            rows = conn.execute(
                """
                SELECT t.*, a.tipo_ativo
                FROM tags_customizadas t
                JOIN ativos a ON a.id = t.ativo_id
                ORDER BY t.id
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def contar_registros(self) -> Dict[str, int]:
        tabelas = [
            "ativos",
            "imagens_placas",
            "ocr_resultados",
            "dados_extraidos",
            "tags_customizadas",
        ]
        contagens: Dict[str, int] = {}
        with self.conexao() as conn:
            for tabela in tabelas:
                contagens[tabela] = conn.execute(
                    f"SELECT COUNT(*) FROM {tabela}"
                ).fetchone()[0]
        return contagens

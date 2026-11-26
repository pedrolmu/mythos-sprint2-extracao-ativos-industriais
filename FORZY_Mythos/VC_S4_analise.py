import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from PIL import Image
from huggingface_hub import hf_hub_download

DATASET_ID = "sergiudanstan/motor-nameplate"
REVISAO_DATASET = "20a1b566f60dc9ccb69d20a513e067f0b30a41a7"
MODELO_DETECCAO = "PP-OCRv5_server_det"
MODELO_RECONHECIMENTO = "en_PP-OCRv5_mobile_rec"
REVISOES_MODELOS = {
    MODELO_DETECCAO: "ca867c897ecbca8873081573a802ad70d499cb94",
    MODELO_RECONHECIMENTO: "267c36e24c331595590fe7bd72bde2436fd286f2",
}
ARQUIVOS_MODELO = ("inference.yml", "inference.json", "inference.pdiparams")
CAMPOS_DATASET = {
    "fabricante": "manufacturer_label_canonical", "modelo": "model_or_cat_no",
    "hp": "hp", "kw": "kw", "rpm": "rpm",
    "tensao": "volts", "corrente": "amps", "frequencia": "hz",
}
PRECISAO_EXIBIDA = {"hp": 2, "kw": 2, "rpm": 1, "frequencia": 1}
VERSOES = ("original", "associado")


def baixar_dataset(nome, cache):
    return hf_hub_download(DATASET_ID, nome, repo_type="dataset", revision=REVISAO_DATASET, cache_dir=cache)


def preparar_lote(referencia, pasta, cache):
    with open(baixar_dataset("metadata.csv", cache), encoding="utf-8-sig", newline="") as arquivo:
        tabela = list(csv.DictReader(arquivo))
    if len(tabela) != 286:
        raise ValueError(f"Esperados 286 registros na revisão fixada. Recebidos: {len(tabela)}.")

    arquivos = []
    for ref in referencia:
        dados = tabela[ref["indice_dataset"]]
        for campo, chave in CAMPOS_DATASET.items():
            valor = dados[chave] or None
            if valor is not None and campo in PRECISAO_EXIBIDA:
                valor = round(float(valor), PRECISAO_EXIBIDA[campo])
            if valor != ref[campo]:
                raise ValueError(f"Referência divergente em {ref['imagem']}, campo {campo}.")
        arquivos.append(dados["file_name"])

    pasta.mkdir()
    def preparar_img(par):
        ref, arquivo = par
        destino = pasta / ref["imagem"]
        with Image.open(baixar_dataset(arquivo, cache)) as imagem:
            rgb = imagem.convert("RGB") if imagem.mode != "RGB" else imagem
            rgb.save(destino, format="JPEG")
            largura, altura = rgb.size
        return {
            "imagem": destino.name,
            "indice_dataset": ref["indice_dataset"],
            "arquivo_dataset": arquivo,
            "largura": largura,
            "altura": altura,
            "sha256": hashlib.sha256(destino.read_bytes()).hexdigest(),
        }

    with ThreadPoolExecutor(max_workers=5) as pool:
        return list(pool.map(preparar_img, zip(referencia, arquivos, strict=True)))


def baixar_modelo(nome, cache):
    arquivos = [
        Path(hf_hub_download(
            f"PaddlePaddle/{nome}", arquivo, revision=REVISOES_MODELOS[nome], cache_dir=cache
        ))
        for arquivo in ARQUIVOS_MODELO
    ]
    return str(arquivos[0].parent), hashlib.sha256(arquivos[-1].read_bytes()).hexdigest()


def carregar_motor(cache):
    os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(cache.parent / "paddlex"))
    os.environ.setdefault("HUB_DATASET_ENDPOINT", "https://modelscope.cn/api/v1/datasets")
    from paddleocr import PaddleOCR

    with ThreadPoolExecutor(max_workers=2) as pool:
        detector, reconhecedor = pool.map(
            lambda nome: baixar_modelo(nome, cache), (MODELO_DETECCAO, MODELO_RECONHECIMENTO)
        )
    motor = PaddleOCR(
        text_detection_model_name=MODELO_DETECCAO,
        text_detection_model_dir=detector[0],
        text_recognition_model_name=MODELO_RECONHECIMENTO,
        text_recognition_model_dir=reconhecedor[0],
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        device="cpu",
        enable_mkldnn=False,
        cpu_threads=4,
    )
    return motor, {MODELO_DETECCAO: detector[1], MODELO_RECONHECIMENTO: reconhecedor[1]}


def comparar(motor, pasta, referencia):
    aquecimento = ler_placa(motor, pasta / referencia[0]["imagem"])
    if aquecimento["erro"] or not aquecimento["linhas_ocr"]:
        raise RuntimeError(f"Aquecimento do PaddleOCR falhou: {aquecimento['erro'] or 'leitura vazia'}")
    extrair_campos_associados(aquecimento["linhas_ocr"], aquecimento["campos"])
    leituras, por_campo = [], []
    for i, ref in enumerate(referencia, start=1):
        leitura = ler_placa(motor, pasta / ref["imagem"])
        inicio = perf_counter()
        campos = extrair_campos_associados(leitura["linhas_ocr"], leitura["campos"])
        tempo_extra = perf_counter() - inicio
        saidas = (leitura, {
            **leitura, "campos": campos,
            "tempo_segundos": leitura["tempo_segundos"] + tempo_extra,
            "tempo_associacao_s": tempo_extra,
        })
        for versao, atual in zip(VERSOES, saidas, strict=True):
            leituras.append({"versao": versao, "tempo_associacao_s": 0.0, **atual})
            for campo in CAMPOS:
                previsto = atual["campos"][campo]
                historico, status = avaliar_campo(campo, ref[campo], previsto, atual["texto_ocr"])
                por_campo.append({
                    "imagem": ref["imagem"], "versao": versao, "campo": campo,
                    "esperado": ref[campo], "previsto": previsto,
                    "acerto_historico": historico, "status_estrito": status,
                })
        print(f"[{i:02d}/{len(referencia)}] {ref['imagem']}", flush=True)
    return leituras, por_campo

import re
from decimal import Decimal
from pathlib import Path
from statistics import mean
from time import perf_counter

import cv2
import numpy as np

CAMPOS = ("fabricante", "modelo", "hp", "kw", "rpm", "tensao", "corrente", "frequencia")
UNIDADES = {
    "hp": r"HP",
    "kw": r"KW",
    "rpm": r"R\.?\s*P\.?\s*M\.?|MIN\s*[-⁻]\s*[1¹]",
    "tensao": r"VOLTS?|V",
    "corrente": r"AMP(?:S|ERES)?|A",
    "frequencia": r"HERTZ|HZ",
}
MARCAS = {
    "abb": r"ABB",
    "baldor-reliance": r"BALDOR(?:[\s·-]+RELIANCE)?",
    "emerson": r"EMERSON",
    "grundfos": r"GRUNDFOS",
    "hoyer": r"HOYER",
    "hyundai": r"HYUNDAI",
    "marathon": r"MARATHON",
    "siemens": r"SIEMENS",
    "teco": r"TECO",
    "weg": r"WEG",
    "yaskawa": r"YASKAWA",
}
NUMERO = r"\d+(?:[.,]\d+)?"
SEQUENCIA = rf"{NUMERO}(?:\s*[/;–-]\s*{NUMERO})*(?:\s*±\s*{NUMERO}\s*%)?"
MODELO = re.compile(
    r"(?<!\w)(?:MODEL(?:O)?|CAT(?:ALOG)?\.?)(?:\s*(?:NO\.?|N[°º]|#))?"
    r"\s*[:#]?\s*([A-Z0-9][A-Z0-9/._-]{0,41})(?![A-Z0-9/._-])"
)
TAMANHO_MINIMO = 400
LADO_MAXIMO = 960


def normalizar_campo(campo, valor):
    if valor is None or not str(valor).strip():
        return None
    texto = str(valor).strip().upper()
    if campo == "fabricante":
        return re.sub(r"[^A-Z0-9]", "", texto) or None
    if campo == "modelo":
        return re.sub(r"\s+", "", texto) or None

    unidade = UNIDADES[campo]
    texto = re.sub(rf"^(?:{unidade})\s*:?\s*", "", texto)
    texto = re.sub(rf"\s*(?:{unidade})$", "", texto)
    if campo == "tensao":
        texto = re.sub(r"\s+[DYΔ]$", "", texto)
    texto = re.sub(r"\s+", "", texto).replace("–", "-")
    if not re.fullmatch(SEQUENCIA, texto):
        return None
    return re.sub(
        NUMERO,
        lambda item: format(Decimal(item[0].replace(",", ".")).normalize(), "f"),
        texto,
    )


def padroes_numericos(campo):
    unidade = UNIDADES[campo]
    # Limites evitam confundir números dentro de códigos ou ler só parte de um valor.
    sufixo = re.compile(
        rf"(?<![\w.,/–-])({SEQUENCIA})\s*(?:{unidade})(?![\w%])"
    )
    prefixo = re.compile(
        rf"(?<!\w)(?:{unidade})(?![A-Z])\s*[:=]?\s*"
        rf"({SEQUENCIA})(?![\w.,/–%-])"
    )
    return sufixo, prefixo


PADROES = {campo: padroes_numericos(campo) for campo in UNIDADES}


def extrair_campos(linhas):
    resultado = dict.fromkeys(CAMPOS)
    blocos = [linha.strip().upper() for linha in linhas if linha.strip()]

    marcas = [
        nome for nome, padrao in MARCAS.items()
        if any(re.search(rf"(?<!\w)(?:{padrao})(?!\w)", bloco) for bloco in blocos)
    ]
    if len(marcas) == 1:
        resultado["fabricante"] = marcas[0]

    modelos = {
        match[1] for bloco in blocos for match in MODELO.finditer(bloco)
        if re.search(r"\d", match[1]) and match[1].strip("._-/")
    }
    if len(modelos) == 1:
        resultado["modelo"] = modelos.pop()

    for campo, (sufixo, prefixo) in PADROES.items():
        candidatos = set()
        for bloco in blocos:
            matches = list(sufixo.finditer(bloco))
            # Em sequências como “3 HP 2 kW”, o sufixo evita atribuir 2 a HP.
            if not matches:
                matches = prefixo.finditer(bloco)
            for match in matches:
                if re.match(r"\s*(?:KG|LBS?)\b", bloco[match.end():]):
                    continue
                candidatos.add(normalizar_campo(campo, match[1]))

        candidatos.discard(None)
        if len(candidatos) == 1:
            resultado[campo] = candidatos.pop()

    return resultado


def normalizar_historico(valor):
    texto = str(valor).upper().strip()
    texto = re.sub(r"(\d+)\.0\b", r"\1", texto)
    texto = texto.replace("/", " ").replace("-", " ").replace(",", ".")
    texto = re.sub(r"\b(?:VOLTS|VOLT|V|AMPS|AMP|A|RPM|HZ|HP|KW)\b", " ", texto)
    texto = re.sub(r"[^A-Z0-9.]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def acerto_historico(esperado, texto_ocr):
    if esperado is None:
        return None
    alvo = normalizar_historico(esperado)
    if not alvo:
        return None
    texto = normalizar_historico(texto_ocr)
    return alvo in texto or (len(alvo.split()) > 1 and all(p in texto for p in alvo.split()))


def avaliar_campo(campo, esperado, previsto, texto_ocr):
    alvo = normalizar_campo(campo, esperado)
    leitura = normalizar_campo(campo, previsto)
    historico = acerto_historico(esperado, texto_ocr)
    if esperado is None or (campo == "fabricante" and alvo == "OTHER"):
        status = "sem_referencia" if leitura is None else "preenchido_sem_referencia"
    elif alvo is None:
        status = "referencia_nao_normalizavel"
    elif leitura is None:
        status = "omitido"
    elif leitura == alvo:
        status = "correto"
    else:
        status = "incorreto"
    return historico, status


def preparar_imagem(imagem):
    altura, largura = imagem.shape[:2]
    menor = min(altura, largura)
    if menor >= TAMANHO_MINIMO:
        return imagem
    escala = min(2.0, TAMANHO_MINIMO / menor, LADO_MAXIMO / max(altura, largura))
    if escala <= 1.0:
        return imagem
    return cv2.resize(imagem, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)


def ler_placa(motor, caminho, refinar=False):
    caminho = Path(caminho)
    inicio = perf_counter()
    linhas, confiancas = [], []
    campos = dict.fromkeys(CAMPOS)
    erro = None
    ampliada = False
    try:
        original = cv2.imdecode(
            np.frombuffer(caminho.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR
        )
        if original is None:
            raise ValueError("Imagem ilegível.")
        imagem = preparar_imagem(original) if refinar else original
        ampliada = imagem.shape[:2] != original.shape[:2]
        # Mantém o caminho JPEG da Sprint 3 na linha de base e em imagens sem ajuste.
        resposta = next(iter(motor.predict(imagem if ampliada else str(caminho))), None)
        if resposta is not None:
            dados = resposta.json["res"]
            linhas = list(map(str, dados["rec_texts"]))
            confiancas = [float(score) for score in dados["rec_scores"]]
        campos = extrair_campos(linhas)
    except Exception as exc:
        erro = f"{type(exc).__name__}: {exc}"
    return {
        "imagem": caminho.name,
        "ampliada": ampliada,
        "tempo_segundos": perf_counter() - inicio,
        "confianca_media": mean(confiancas) if confiancas else None,
        "linhas_ocr": linhas,
        "confiancas_ocr": confiancas,
        "texto_ocr": " ".join(linhas),
        "campos": campos,
        "erro": erro,
    }

# Etiquetas reconhecidas em blocos de OCR separados dos valores.
ROTULOS_NUMERICOS = {
    "hp": r"H[.\s]*P\.?",
    "kw": r"K[.\s]*W\.?",
    "rpm": r"R[.\s]*P[.\s]*M\.?|MIN\s*[-/'⁻]\s*[1¹]?",
    "tensao": r"VOLTS?|V(?:[.\s]*[AΔD]?[ /]*Y)?",
    "corrente": r"AMP(?:S|ERES)?\.?|A(?:[.\s]*[ΔD]?[ /]*Y)?",
    "frequencia": r"HERTZ|HZ",
}
ROTULOS_TABELA = {
    **ROTULOS_NUMERICOS,
    "ignorar": r"COS\S*|P[.\s]*F\.?|DUTY|CONN(?:ECTION)?|TORQUE",
}
PADRAO_MODELO_TECNICO = {
    0: r"MODEL(?:O)?|CAT(?:ALOG)?\.?",
    1: r"TYPE\.?|TIPO|ORD\.?",
}
LIMITE_PLAUSIVEL = {
    "hp": (0, 5000), "kw": (0, 4000), "rpm": (40, 200000),
    "tensao": (12, 15000), "corrente": (0, 20000), "frequencia": (10, 500),
}


def identificar_rotulo(bloco, mapa):
    texto = bloco.strip(" :=")
    return next((campo for campo, regex in mapa.items() if re.fullmatch(regex, texto)), None)


def normalizar_candidato(campo, texto):
    bruto = texto.strip()
    # A barra denota fração em uma expressão simples de potência fracionária.
    if campo == "hp" and re.fullmatch(r"[1-9]/(?:2|4|8|16|32)", bruto):
        numerador, denominador = map(Decimal, bruto.split("/"))
        if numerador < denominador:
            bruto = str(numerador / denominador)
    if not re.fullmatch(SEQUENCIA, bruto):
        return None
    valor = normalizar_campo(campo, bruto)
    if valor is None:
        return None
    minimo, maximo = LIMITE_PLAUSIVEL[campo]
    if any(not minimo <= float(v) <= maximo for v in re.split(r"[/;-]", valor.partition("±")[0])):
        return None
    if campo in {"hp", "kw", "rpm", "frequencia"} and any(s in valor for s in "/;-±"):
        return None
    return valor


def candidatos_da_tabela(blocos, rotulos):
    candidatos = {campo: set() for campo in ROTULOS_NUMERICOS}
    i = 0
    while i < len(blocos):
        if rotulos[i] is None:
            i += 1
            continue
        inicio = i
        while i < len(blocos) and rotulos[i] is not None:
            i += 1
        cabecalho = rotulos[inicio:i]
        campos = [campo for campo in cabecalho if campo != "ignorar"]
        if len(campos) < 3 or len(set(campos)) != len(campos):
            continue
        if i + len(cabecalho) > len(blocos):
            continue

        primeira_linha = {}
        for campo, bloco in zip(cabecalho, blocos[i:i + len(cabecalho)], strict=True):
            if campo != "ignorar":
                valor = normalizar_candidato(campo, bloco)
                if valor is not None:
                    primeira_linha[campo] = valor
        # Um cabeçalho e sua primeira linha só são associados com correspondência integral.
        if len(primeira_linha) == len(campos):
            for campo, valor in primeira_linha.items():
                candidatos[campo].add(valor)
    return candidatos


def candidatos_de_modelo(blocos):
    for tipos in PADRAO_MODELO_TECNICO.values():
        prefixo = rf"(?:{tipos})(?:\s*(?:NO\.?|N[°º]|#))?"
        rotulo_isolado = re.compile(rf"{prefixo}\s*[:#.]?")
        rotulo_com_valor = re.compile(rf"{prefixo}\s*[:#.]?\s*([A-Z0-9][A-Z0-9/._ -]{{0,41}})")
        encontrados = {}
        for i, bloco in enumerate(blocos):
            if rotulo_isolado.fullmatch(bloco):
                valor = blocos[i + 1] if i + 1 < len(blocos) else ""
            elif match := rotulo_com_valor.fullmatch(bloco):
                valor = match[1].strip()
            else:
                continue
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9/._ -]{1,41}", valor):
                continue
            if re.search(r"\d", valor):
                encontrados[normalizar_campo("modelo", valor)] = valor
        if encontrados:
            return set(encontrados.values())
    return set()


def extrair_campos_associados(linhas, campos_iniciais=None):
    """Preserva campos explícitos e usa contexto de blocos para recuperar omissões."""
    campos = extrair_campos(linhas) if campos_iniciais is None else campos_iniciais.copy()
    blocos = [re.sub(r"\s+", " ", linha.strip().upper()) for linha in linhas if linha.strip()]
    rotulos = [identificar_rotulo(bloco, ROTULOS_TABELA) for bloco in blocos]
    tabela = candidatos_da_tabela(blocos, rotulos)
    vizinhos = {campo: set() for campo in ROTULOS_NUMERICOS}

    for i, campo in enumerate(rotulos[:-1]):
        if campo not in vizinhos or (i and rotulos[i - 1] is not None):
            continue
        valor = normalizar_candidato(campo, blocos[i + 1])
        if valor is not None:
            vizinhos[campo].add(valor)

    for campo in ROTULOS_NUMERICOS:
        conjunto = vizinhos[campo] | tabela[campo]
        if campos[campo] is None and len(conjunto) == 1:
            campos[campo] = conjunto.pop()

    if campos["modelo"] is None:
        modelos = candidatos_de_modelo(blocos)
        if len(modelos) == 1:
            campos["modelo"] = modelos.pop()
    return campos

def totalizar_campos(detalhe):
    historico = detalhe["acerto_historico"].dropna()
    status = detalhe["status_estrito"]
    acertos = int(status.eq("correto").sum())
    avaliados = int(status.isin(["correto", "incorreto", "omitido"]).sum())
    return {
        "avaliados_historico": len(historico),
        "acertos_historico": int(historico.sum()),
        "acuracia_historica_pct": 100 * historico.mean() if len(historico) else None,
        "avaliados_estrito": avaliados,
        "acertos_estrito": acertos,
        "acuracia_estrita_pct": 100 * acertos / avaliados if avaliados else None,
        "incorretos": int(status.eq("incorreto").sum()),
        "omitidos": int(status.eq("omitido").sum()),
        "preenchidos_sem_referencia": int(status.eq("preenchido_sem_referencia").sum()),
        "referencias_nao_normalizaveis": int(status.eq("referencia_nao_normalizavel").sum()),
    }

def gerar_resumos(leituras, por_campo):
    detalhe = pd.DataFrame(por_campo)
    observacoes = pd.DataFrame(leituras)
    linhas_resumo = []
    linhas_campos = []
    for versao in VERSOES:
        recorte = detalhe.loc[detalhe["versao"].eq(versao)]
        placas = observacoes.loc[observacoes["versao"].eq(versao)]
        tempos_validos = placas.loc[placas["erro"].isna(), "tempo_segundos"]
        linhas_resumo.append({
            "versao": versao,
            **totalizar_campos(recorte),
            "imagens": len(placas),
            "tempo_extra_mediano_s": placas["tempo_associacao_s"].median(),
            "erros_execucao": int(placas["erro"].notna().sum()),
            "leituras_vazias_sem_excecao": int(sum(
                not placa["linhas_ocr"] and placa["erro"] is None
                for placa in placas.to_dict("records")
            )),
            "latencia_media_s_sem_excecao": tempos_validos.mean(),
            "latencia_mediana_s_sem_excecao": tempos_validos.median(),
            "latencia_p95_s_sem_excecao": tempos_validos.quantile(0.95),
        })
        for campo in CAMPOS:
            linhas_campos.append({
                "versao": versao, "campo": campo,
                **totalizar_campos(recorte.loc[recorte["campo"].eq(campo)]),
            })

    resumo = pd.DataFrame(linhas_resumo).set_index("versao")
    resumo_campos = pd.DataFrame(linhas_campos)
    return resumo, resumo_campos

def gerar_graficos(resumo, campos, saida):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator, PercentFormatter

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": "#182b42"})
    paisagem = {"original": "#526780", "associado": "#087c70"}
    fig, ax = plt.subplots(figsize=(8, 2.65), layout="constrained")
    segmentos = [
        ("acertos_estrito", "Corretos", "#087c70"),
        ("incorretos", "Incorretos", "#c26137"),
        ("omitidos", "Omitidos", "#c9d3e0"),
    ]
    for y, versao in enumerate(VERSOES):
        inicio = 0
        for coluna, legenda, cor in segmentos:
            n = int(resumo.loc[versao, coluna])
            ax.barh(y, n, left=inicio, color=cor, height=.45, label=legenda if y == 0 else "_nolegend_")
            if n:
                ax.text(inicio + n / 2, y, str(n), va="center", ha="center",
                        color="#182b42" if coluna == "omitidos" else "white", fontweight="bold")
            inicio += n
    ax.set_yticks([0, 1], ["Original", "Com associação"])
    ax.invert_yaxis()
    ax.set_xlabel("Campos com valor esperado")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=7))
    ax.set_title("Resultado por campo avaliado", loc="left", fontweight="bold", pad=12)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.27), ncols=3, frameon=False, fontsize=10)
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.savefig(saida / "grafico_resultado_global.png", dpi=180, facecolor="white")
    plt.close(fig)

    rotulos = ["Fabricante", "Modelo", "HP", "kW", "RPM", "Tensão", "Corrente", "Frequência"]
    fig, ax = plt.subplots(figsize=(8, 4.0), layout="constrained")
    for offset, versao in zip((-.17, .17), VERSOES, strict=True):
        valores = campos.loc[campos["versao"].eq(versao)].set_index("campo").reindex(CAMPOS)
        barras = ax.barh([i + offset for i in range(len(CAMPOS))], valores["acuracia_estrita_pct"],
                        height=.29, color=paisagem[versao], label="Original" if versao=="original" else "Com associação")
        etiquetas = [f"{a}/{b}" for a, b in zip(valores["acertos_estrito"], valores["avaliados_estrito"], strict=True)]
        ax.bar_label(barras, labels=etiquetas, padding=3, fontsize=8.5, color="#182b42")
    ax.set_yticks(range(len(CAMPOS)), rotulos)
    ax.invert_yaxis()
    ax.set_xlim(0, 112)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_title("Acertos por campo informado na referência", loc="left", fontweight="bold", pad=12)
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.12), ncols=2, frameon=False, fontsize=10)
    ax.spines[["left", "right", "top"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    fig.savefig(saida / "grafico_por_campo.png", dpi=180, facecolor="white")
    plt.close(fig)

def executar(args):
    args.saida.mkdir(parents=True)
    os.environ["MPLBACKEND"] = "Agg"
    os.environ.setdefault("MPLCONFIGDIR", str(args.saida.parent / "config_matplotlib"))
    pasta_imagens = args.saida / "imagens"
    referencia = json.loads(args.referencia.read_text(encoding="utf-8"))
    print("Preparando o lote com a revisão fixada...", flush=True)
    manifesto = preparar_lote(referencia, pasta_imagens, args.cache)
    print(f"{len(manifesto)} imagens preparadas e conferidas.", flush=True)
    print("Carregando o PaddleOCR na CPU...", flush=True)
    motor, hashes = carregar_motor(args.cache)
    leituras, por_campo = comparar(motor, pasta_imagens, referencia)
    resumo, resumo_campos = gerar_resumos(leituras, por_campo)
    pd.DataFrame(manifesto).to_csv(args.saida / "manifesto.csv", index=False)
    pd.DataFrame(referencia).to_csv(args.saida / "referencia.csv", index=False)
    pd.DataFrame(por_campo).to_csv(args.saida / "avaliacao_por_imagem_campo.csv", index=False)
    resumo.to_csv(args.saida / "resumo.csv")
    resumo_campos.to_csv(args.saida / "resumo_por_campo.csv", index=False)
    gerar_graficos(resumo, resumo_campos, args.saida)
    (args.saida / "leituras.json").write_text(
        json.dumps(leituras, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    ambiente = {
        "origem_imagens": "dataset_reconstruido",
        "dataset": DATASET_ID,
        "revisao_dataset": REVISAO_DATASET,
        "referencia": "VC_S3.ipynb, célula 31, precisão da tabela exibida",
        "python": platform.python_version(),
        "plataforma": platform.platform(),
        "pacotes": {pacote: version(pacote) for pacote in (
            "paddlepaddle", "paddleocr", "paddlex", "pandas", "numpy", "Pillow", "huggingface-hub", "matplotlib",
        )},
        "opencv": cv2.__version__,
        "pesos": {nome: {"revisao": revisao, "sha256": hashes[nome]}
                  for nome, revisao in REVISOES_MODELOS.items()},
        "dispositivo": "cpu",
        "cpu_threads": 4,
        "enable_mkldnn": False,
        "benchmark": "Uma leitura de OCR direto por placa, com duas saídas de pós-processamento.",
    }
    (args.saida / "ambiente.json").write_text(
        json.dumps(ambiente, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if args.imagem:
        resultado = ler_placa(motor, args.imagem)
        resultado["campos"] = extrair_campos_associados(resultado["linhas_ocr"], resultado["campos"])
        (args.saida / "imagem_propria.json").write_text(
            json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    pacote = shutil.make_archive(str(args.saida), "zip", root_dir=args.saida)
    print(f"Concluído: {len(referencia)} leituras de OCR e {len(leituras)} saídas comparadas. Arquivo: {pacote}", flush=True)
    display_columns = ["acuracia_historica_pct", "acuracia_estrita_pct",
                       "omitidos", "incorretos", "erros_execucao"]
    print(resumo[display_columns].round(3).to_string(), flush=True)
    if int(resumo["erros_execucao"].sum()):
        print("Atenção: confira as exceções em leituras.json antes de interpretar a comparação.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validação pareada FORZY Sprint 4")
    parser.add_argument("--referencia", type=Path, required=True)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--imagem", type=Path, help="JPEG ou PNG opcional para demonstração.")
    executar(parser.parse_args())

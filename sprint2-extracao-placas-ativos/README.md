# Sprint 2 – Extração Inteligente de Dados de Placas Industriais

## Grupo Mythos

### Integrantes

- Nicolas Lemos Ribeiro — RM 553273
- Ricardo de Paiva Melo — RM 565522
- Luís Fernando de Oliveira Salgado — RM 561401
- Pedro Leal Murad — RM 565460
- Murilo Benhossi — RM 562358
- Jonas Alaf — RM 566479

## Repositório Oficial

https://github.com/pedrolmu/mythos-sprint2-extracao-ativos-industriais
Aplicação Python profissional para extração estruturada de informações técnicas em placas de ativos industriais, evoluindo o pipeline exploratório da Sprint 1 (notebook Colab) para um sistema modular com banco de dados SQLite.

## Equipe

Projeto FIAP — Visão Computacional (Sprint 2).

## Evolução Sprint 1 → Sprint 2

| Aspecto | Sprint 1 | Sprint 2 |
|---------|----------|----------|
| Formato | Notebook Google Colab | Aplicação Python modular |
| OCR | EasyOCR (exploratório) | EasyOCR (estratégia oficial) |
| Extração | Regex fixa para motores | Dicionário de TAGs por tipo de ativo |
| Saída | CSVs (`ocr_resultados.csv`, `dados_extraidos.csv`) | CSVs + SQLite |
| Tipos de ativo | Genérico | Motor, Bomba, Válvula, Atuador, Braço Robótico, Prensa |
| Customização | Não | TAGs customizadas pelo usuário |

### Estratégia selecionada

Com base nos resultados da Sprint 1, a combinação **OpenCV (pré-processamento) + EasyOCR + regex orientada por dicionário de TAGs** foi mantida por oferecer o melhor equilíbrio entre implementação, custo computacional e capacidade de extração em placas industriais multilíngues.

## Arquitetura

```
app/
├── data/
│   ├── input/              # Imagens de entrada
│   ├── output/             # Imagens pré-processadas
│   ├── ocr_resultados.csv  # Saída OCR (compatível Sprint 1)
│   └── dados_extraidos.csv # Campos extraídos
├── database/
│   └── ativos.db           # Banco SQLite
├── src/
│   ├── preprocessamento.py # OpenCV: resize, CLAHE, denoise
│   ├── ocr_engine.py       # EasyOCR
│   ├── dicionario_tags.py  # TAGs padrão por tipo de ativo
│   ├── extrator_campos.py  # Extração via regex
│   ├── banco.py            # Persistência SQLite
│   └── pipeline.py         # Orquestração do fluxo
├── main.py                 # CLI principal
├── demo_consulta_banco.py  # Consulta ao banco
└── requirements.txt
```

## Fluxo de processamento

```mermaid
flowchart LR
    A[Imagem da placa] --> B[Pré-processamento OpenCV]
    B --> C[OCR EasyOCR]
    C --> D[Texto bruto + confiança]
    D --> E[Extrator de campos]
    E --> F{Dicionário TAGs}
    F --> G[Campos estruturados]
    G --> H[(SQLite)]
    G --> I[CSV]
```

1. **Entrada**: caminho da imagem, tipo do ativo e TAGs customizadas opcionais.
2. **Pré-processamento**: redimensionamento 2x, escala de cinza, CLAHE e `fastNlMeansDenoising`.
3. **OCR**: EasyOCR em inglês (`en`), com tratamento de erro quando nenhum texto é detectado.
4. **Extração**: regex aplicadas conforme TAGs padrão do tipo de ativo + TAGs customizadas.
5. **Persistência**: gravação em SQLite e atualização dos CSVs.

## Banco de dados (SQLite)

Arquivo: `database/ativos.db`

| Tabela | Descrição |
|--------|-----------|
| `ativos` | Tipo do ativo e data de cadastro |
| `imagens_placas` | Caminhos original/processado e data |
| `ocr_resultados` | Texto bruto e confiança média |
| `dados_extraidos` | TAG, valor, unidade e origem (`padrao` / `customizada`) |
| `tags_customizadas` | TAGs definidas pelo usuário por ativo |

## Dicionário de TAGs padrão

### Motor
`fabricante`, `modelo`, `numero_serie`, `potencia_kw`, `potencia_cv`, `tensao_v`, `corrente_a`, `frequencia_hz`, `rotacao_rpm`, `grau_protecao_ip`, `frame`, `classe_isolamento`

### Bomba
`fabricante`, `modelo`, `numero_serie`, `potencia_kw`, `vazao`, `pressao`, `altura_manometrica`, `rotacao_rpm`, `temperatura_maxima`

### Válvula
`fabricante`, `modelo`, `numero_serie`, `diametro`, `pressao_nominal`, `material`, `temperatura_operacao`, `norma`

Outros tipos (`Atuador`, `Braço Robótico`, `Prensa`) utilizam TAGs genéricas e podem ser estendidos com TAGs customizadas.

## Instalação

```bash
cd app
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> **Nota:** na primeira execução o EasyOCR baixa os modelos de detecção e reconhecimento (~100 MB).

## Como executar

### Demonstração (3 tipos de ativo com CSVs da Sprint 1)

```bash
python main.py --demo
python demo_consulta_banco.py
```

Importa exemplos de **Motor**, **Bomba** e **Válvula** a partir dos CSVs existentes, extrai campos e grava no banco.

### Processar imagem real

Coloque a imagem em `data/input/` e execute:

```bash
python main.py --imagem data/input/placa_motor.jpg --tipo Motor
```

### TAG customizada

```bash
python main.py --imagem placa.jpg --tipo Bomba \
  --tag-custom "identificacao=(PUMP\s*NO\.?\s*\d+)" \
  --tag-custom "vazao=(\d+)\s*GPM|GPM"
```

### Listar tipos e TAGs

```bash
python main.py --listar-tipos
python main.py --listar-tipos --tags-de Motor
```

## Tratamento de erros

- Imagem inválida ou não encontrada → `ErroPreprocessamento`
- OCR sem texto detectado → `ErroOCR` (registro salvo com campos vazios para auditoria)
- Tipo de ativo inválido → mensagem com tipos suportados

## Dependências principais

- Python 3.10+
- OpenCV
- EasyOCR
- SQLite (biblioteca padrão)

## Licença

Projeto acadêmico — FIAP.
## Resultados Obtidos

Foram processados ativos dos tipos:

- Motor
- Bomba
- Válvula

A aplicação realizou:

- Pré-processamento OpenCV
- OCR com EasyOCR
- Extração por TAGs
- TAGs customizadas
- Persistência SQLite
- Consulta estruturada dos registros

## Evolução da Sprint 1

A Sprint 1 concentrou-se na validação do OCR e da extração preliminar.

A Sprint 2 evoluiu para uma arquitetura modular contendo banco de dados, dicionário de TAGs, cadastro de TAGs customizadas e pipeline completo de processamento.

Repositório Oficial

https://github.com/pedrolmu/mythos-sprint2-extracao-ativos-industriais

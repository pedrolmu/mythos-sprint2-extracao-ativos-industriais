# FORZY — Sprint 4 de Visão Computacional

**Grupo Mythos**

- Nicolas Lemos Ribeiro — RM 553273
- Ricardo de Paiva Melo — RM 565522
- Luís Fernando de Oliveira Salgado — RM 561401
- Pedro Leal Murad — RM 565460
- Murilo Benhossi — RM 562358
- Jonas Alaf — RM 566479

  [GitHub](https://github.com/pedrolmu/mythos-sprint2-extracao-ativos-industriais)

Este pacote lê placas de motores com PaddleOCR e extrai fabricante, modelo, potência, rotação, tensão, corrente e frequência. A melhoria desta Sprint combina rótulos próximos no texto e a posição dos valores em tabelas da placa. O arquivo `VC_S4_analise.py` conserva a versão anterior para comparação; `VC_S4_melhorada.py` executa o refinamento.

## Resultado que conseguimos reproduzir

| Versão | Avaliados | Corretos | Incorretos | Omitidos | Acurácia estrita |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 173 | 25 | 12 | 136 | 14,45% |
| Associação anterior | 173 | 56 | 21 | 96 | 32,37% |
| Refinada | 173 | 104 | 24 | 45 | 60,12% |

São 30 imagens. O mesmo texto de OCR foi usado nas três versões; a comparação mede o **pós-processamento**, não uma melhora da leitura óptica. As regras foram ajustadas olhando este lote. Falta testar em placas novas para estimar o desempenho fora dele. Alguns valores da referência também parecem divergir da foto, como explicado em `Relatorio_Final.md`.

## Rodar no Mac

Recomendado: Python 3.13 em Apple Silicon. Na pasta extraída do ZIP:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python VC_S4_melhorada.py --validar --saida resultado_refinado
```

O último comando usa as leituras já registradas em `validacao_executada/`. Gera CSV por placa e campo, resumo, previsões JSON e gráfico. Não precisa baixar as imagens ou os pesos para refazer essa comparação; as dependências Python ainda precisam ser instaladas.

Para ler uma imagem nova (JPEG ou PNG), com acesso à internet na primeira execução para baixar os pesos fixados:

```bash
python VC_S4_melhorada.py --imagem caminho/placa.jpg --cache .cache_vc_s4 --saida minha_leitura
```

A saída fica em `minha_leitura/imagem_propria.json`. Para reproduzir a versão anterior completa, com o OCR das 30 imagens, use o comando histórico:

```bash
HF_HUB_DISABLE_XET=1 python VC_S4_analise.py \
  --referencia referencia.json --cache .cache_vc_s4 --saida resultado_original
```

Esse comando acessa o dataset e os pesos na primeira execução. `VC_S4.ipynb` apresenta a versão refinada, a comparação e os gráficos. O notebook anterior está preservado em `historico/VC_S4_associacao_anterior.ipynb`. A versão refinada também pode ser usada diretamente pelo arquivo Python acima.

## Arquivos

| Arquivo | Uso |
| --- | --- |
| `VC_S4_melhorada.py` | Leitura de imagem e comparação das três versões |
| `VC_S4_analise.py` | Implementação anterior preservada |
| `experimentar.py`, `geometry_extract.py` | Associação de rótulos, números e colunas de tabela |
| `graficos_sprint4.py` | Gráficos da comparação do notebook |
| `validacao_executada/` | Imagens, referência, OCR, caixas, hashes e resultados anteriores |
| `validacao_refinada/` | Previsões, detalhes, resumos e gráfico desta rodada |
| `Relatorio_Final.md` | Histórico, método, limitações e próximos passos |

O OCR de **placas de veículos**, as TAGs e o **SQLite** fizeram parte de protótipos anteriores, mas não estão no caminho de execução desta validação de placas de motores. Os valores sem referência não entram nos 173 campos avaliáveis. A acurácia histórica de procura no texto OCR (75,69%) usa outro critério e não deve ser comparada com os percentuais da tabela.

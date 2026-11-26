# FORZY — Relatório final de Visão Computacional

## O caminho até a Sprint 4

Na Sprint 1, o grupo experimentou recortes de imagens a partir de anotações YOLO, tratamento com OpenCV, EasyOCR e exportação para CSV. A Sprint 2 organizou um aplicativo com módulos, TAGs e SQLite. Na Sprint 3, foram comparadas abordagens como EasyOCR, PaddleOCR e Qwen2.5-VL para ler dados de placas de motores. A Sprint 4 se concentrou no problema que restou: o OCR muitas vezes reconhecia um número, mas o programa não sabia a qual campo ele pertencia.

O protótipo avaliado aqui recebe uma foto de uma placa industrial. O PaddleOCR devolve texto e posição dos blocos. As regras identificam fabricante, modelo, HP, kW, RPM, tensão, corrente e frequência. A saída é um JSON para uma imagem; no lote de validação, também há CSV por campo e gráficos. A demonstração atual não usa reconhecimento de placas de veículos, dicionário de TAGs nem banco SQLite.

## O ajuste feito

Mantivemos o mesmo PaddleOCR e sua configuração anterior. Acrescentamos pequenas regras para ligar rótulos e valores separados, interpretar potência escrita em pares e reconhecer colunas e a primeira linha de tabelas pela posição dos blocos. Uma leitura explícita da versão anterior só é substituída quando a tabela a completa. Isso recupera campos antes omitidos sem mudar a leitura óptica. O código está em `experimentar.py`, `geometry_extract.py` e `VC_S4_melhorada.py`.

## Como medimos

Foram usadas as 30 fotos e a referência da validação anterior, com 173 campos que tinham resposta esperada. A versão original, a associação anterior e a versão refinada receberam **as mesmas linhas de OCR**. Conferimos que as linhas da nova extração de posições coincidiam com as linhas arquivadas. Um campo conta como correto somente quando o valor normalizado é igual ao esperado naquele campo. O detalhamento de cada decisão está em `validacao_refinada/comparacao_por_campo.csv`; imagens, OCR e referência ficam em `validacao_executada/`.

| Versão | Correto | Incorreto | Omitido | Acurácia estrita |
| --- | ---: | ---: | ---: | ---: |
| Original | 25 | 12 | 136 | 14,45% |
| Associação anterior | 56 | 21 | 96 | 32,37% |
| Refinada | 104 | 24 | 45 | 60,12% |

O aumento foi de 48 campos corretos em relação à associação anterior. Também há três valores incorretos a mais, em boa parte porque o programa passou a preencher campos antes vazios. Não observamos um campo que a associação anterior acertava e a versão refinada passou a errar neste lote. A taxa histórica de 75,69% apenas procurava o valor em qualquer posição do texto OCR; ela não mede associação ao campo e não é comparável a esta tabela.

## Cuidados na interpretação

As regras foram escolhidas examinando estas mesmas 30 placas. Portanto, 60,12% é o desempenho **neste lote**, não uma estimativa em imagens inéditas. Também não medimos uma redução de tempo de execução: a leitura de OCR foi reaproveitada e o tempo adicional desta etapa não foi comparado formalmente.

Encontramos pontos da referência que precisam de revisão visual antes de uma conclusão definitiva. Na foto `placa_06.jpg` lemos 18,5 kW, 25 HP e 31,10 A, enquanto a referência registra 11,5 kW, 15 HP e 21 A. Na `placa_22.jpg`, a primeira linha parece trazer 230/400 V, 1 HP e 0,75 kW, ao passo que a referência registra 230/460 V, 0,75 HP e 0,55 kW. Na `placa_15.jpg`, o valor 1,73 kW parece pertencer à linha de 60 Hz, embora a referência o combine com 50 Hz. São divergências observadas na inspeção das fotos, ainda sujeitas à conferência humana; **não alteramos a referência nem o denominador** para melhorar a nota.

## Situação da entrega

O protótipo lê uma imagem nova e a rodada arquivada pode ser reavaliada sem repetir OCR. O README traz os comandos para Mac, arquivos de saída e acesso à internet necessário no primeiro uso dos modelos. O notebook refinado mostra a tabela e o gráfico com poucos textos. O próximo teste útil é reservar placas que não foram usadas no ajuste, revisar as três referências acima e verificar manualmente os erros restantes, sobretudo modelo e corrente. O resultado atual representa um avanço mensurado, mas ainda não é acurácia de produção.

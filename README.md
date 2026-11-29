# Capivarômetro

Quem vence a partida de xadrez? O Capivarômetro estima a chance de vitória antes do primeiro lance e mostra, em partidas reais, como essa chance muda lance a lance, destacando o lance que virou o jogo: a capivarada.

MVP da sprint Qualidade de Software, Segurança e Sistemas Inteligentes (PUC-Rio).

![Tela do Capivarômetro com a previsão, as partidas parecidas e a partida lance a lance](docs/screenshot.png)

## O que o app faz

1. **Antes da partida.** Você informa o rating das brancas, o rating das pretas e o ritmo. O app mostra a chance de cada lado segundo o modelo treinado e segundo a fórmula Elo, lado a lado.
2. **Partidas reais parecidas.** Busca partidas reais com ratings a até 50 pontos dos informados e compara o que o modelo previa com o que aconteceu.
3. **A partida, lance a lance.** Ao clicar numa partida, o app mostra o gráfico da chance das brancas a cada lance, os lances, o resultado real, se o modelo acertou e o lance que virou o jogo.

As partidas exibidas são do conjunto de teste: o modelo nunca as viu durante o treino.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `notebook/` | Notebook do Colab: análise, treino, avaliação e exportação do modelo |
| `data/` | Dataset pseudonimizado (carregado pelo notebook por URL) e o script que o gerou |
| `api/` | Back-end em Python (Flask) com o modelo embarcado em `api/model/` |
| `front/` | Front-end em HTML, CSS e JavaScript puros |
| `tests/` | Testes automatizados com PyTest |
| `.github/workflows/` | GitHub Actions: Flake8 e PyTest a cada push |

## Notebook

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/pedroamericodev/capivarometro/blob/main/notebook/capivarometro.ipynb)

O notebook roda do início ao fim no Google Colab, sem configuração: abra pelo botão acima e use "Executar tudo". Ele carrega o dataset direto deste repositório.

## Como rodar

Requisito: Python 3.13 (versão usada no desenvolvimento e na integração contínua).

### 1. Clonar e criar o ambiente virtual

```bash
git clone https://github.com/pedroamericodev/capivarometro.git
cd capivarometro
python -m venv .venv
```

Ativar o ambiente:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux ou macOS
source .venv/bin/activate
```

### 2. Subir a API

```bash
pip install -r api/requirements.txt
python api/app.py
```

A API fica em `http://127.0.0.1:5000`. A documentação Swagger abre em `http://127.0.0.1:5000/openapi/swagger`.

### 3. Subir o front-end

Em outro terminal, na pasta do repositório:

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory front
```

Abra `http://localhost:8000` no navegador.

O front precisa ser servido nessa porta: a API só aceita chamadas vindas de `http://localhost:8000` e `http://127.0.0.1:8000`. Para usar outra origem, defina a variável de ambiente `CORS_ORIGINS` antes de subir a API.

### 4. Rodar os testes

```bash
pip install -r requirements-dev.txt
pytest
flake8 api tests data
```

## Rotas da API

| Rota | O que faz |
|---|---|
| `POST /predict` | Recebe ratings e ritmo e devolve a chance antes da partida, pelo modelo e pela fórmula Elo |
| `GET /games/similar` | Partidas reais do conjunto de teste com ratings próximos: resumo e lista |
| `GET /games/<id>` | Uma partida do conjunto de teste: lances, chance lance a lance e lance da virada |

Exemplo:

```bash
curl -X POST http://127.0.0.1:5000/predict \
  -H "Content-Type: application/json" \
  -d '{"white_rating": 1800, "black_rating": 1500, "base_min": 10, "increment_s": 0}'
```

```json
{"elo": {"black": 0.151, "white": 0.849}, "model": {"black": 0.2311, "white": 0.7689}}
```

## Modelo e resultados

**Problema.** Classificação binária: dado o rating dos dois jogadores, o ritmo e a situação do tabuleiro num certo lance, prever se vencem as brancas ou as pretas.

**Dados.** *Chess Game Dataset (Lichess)*, publicado por datasnaek no Kaggle com licença CC0. Depois de remover 946 partidas duplicadas e os empates, ficaram 18.224 partidas. Cada partida vira "fotos" da posição nos lances 0, 10, 20, 30 e 40, com 10 atributos (ratings, ritmo, número do lance e material de cada lado): 59.225 fotos no total. A separação entre treino e teste é feita por partida, para que fotos da mesma partida não fiquem dos dois lados.

**Algoritmos comparados.** KNN, Árvore de Decisão, Naive Bayes e SVM, em pipelines com dados originais, padronizados e normalizados, com validação cruzada agrupada por partida e otimização de hiperparâmetros.

**Modelo escolhido.** Árvore de Decisão (`max_depth=5`, `min_samples_leaf=200`).

| Medida | Resultado |
|---|---|
| Acurácia na validação cruzada | 69,1% |
| Acurácia no conjunto de teste (11.834 fotos de 3.645 partidas) | 68,7% |
| Acurácia antes do primeiro lance | 64,7% |
| Acurácia no lance 40 | 80,6% |

**O que os dados mostraram.**

- O favorito vence menos do que a fórmula Elo promete. Com mais de 500 pontos de diferença, a fórmula dá 97% e o resultado real é 88%.
- Antes do primeiro lance, nenhum modelo supera a regra "maior rating vence" (cerca de 65%). Durante a partida, o material no tabuleiro passa a decidir.
- O modelo empata em acurácia com a regra "mais material vence; no empate, maior rating". O ganho dele é a probabilidade calibrada: quando o app diz 77% para as brancas, as brancas vencem perto de 77% das vezes.

**Limitações.**

- O modelo conta peças, não entende a posição (tática, mate iminente, rei exposto). Por isso o gráfico anda em degraus e só reage quando uma peça sai do tabuleiro.
- Empates ficaram de fora (cerca de 5% das partidas).
- Os ratings do dataset vão de cerca de 800 a 2.700. Fora dessa faixa o modelo não foi treinado e a API recusa a entrada.
- Só 23% das partidas chegam ao lance 40, então há menos dados para o fim de jogo.

A análise completa está no notebook.

## Testes e qualidade

- **Barreira de qualidade do modelo.** `tests/test_model.py` avalia o modelo no *golden dataset* (`api/model/golden_test.csv`) e exige acurácia mínima de 67%. Um modelo retreinado que fique abaixo disso reprova, e o teste confirma que um modelo inútil (que sempre responde "brancas", 51,5%) é reprovado.
- **Testes da API.** `tests/test_api.py` cobre entradas válidas, entradas recusadas, a regra de só exibir partidas do conjunto de teste e a recusa de um arquivo de modelo adulterado.
- **Estilo.** Código Python no padrão PEP 8, conferido com Flake8.
- **Integração contínua.** O GitHub Actions roda Flake8 e PyTest a cada push.

No código da API, cada módulo tem uma responsabilidade:

| Módulo | Responsabilidade |
|---|---|
| `model_loader.py` | Carregar o modelo, conferindo a integridade do arquivo |
| `predictor.py` | Montar os atributos e obter a probabilidade do modelo |
| `evaluator.py` | Medir a acurácia e aprovar ou reprovar um modelo |
| `game_repository.py` | Guardar e buscar as partidas do conjunto de teste |
| `game_analysis.py` | Calcular a chance lance a lance e o lance da virada |
| `schemas.py` | Definir e validar os formatos de entrada e saída |
| `app.py` | Rotas, tratamento de erros e CORS |

## Segurança

| Risco | O que foi feito |
|---|---|
| Dado pessoal no dataset (LGPD) | O arquivo original traz o nome de usuário dos jogadores e o id da partida no Lichess, que leva à página com os nomes. O repositório só publica a versão tratada por `data/anonymize.py`: nomes trocados por códigos (`P00001`, ...), id substituído por um número sequencial e datas removidas. O mapa nome → código nunca é salvo |
| Minimização de dados | Os códigos de jogador não entram no modelo, e a API não devolve nenhuma identificação de jogador |
| Reidentificação | Risco residual declarado: alguém poderia procurar no Lichess uma partida com os mesmos lances e ratings. Aceito para o propósito do estudo |
| Desserialização insegura (`pickle`) | Carregar um `.pkl` executa código. A API calcula o SHA-256 do arquivo e só o carrega se bater com o hash registrado na exportação; com hash diferente, ela não sobe |
| Entrada maliciosa ou fora do domínio | Toda entrada é validada por tipo e faixa (ratings de 800 a 2.700, ritmo de 0 a 180, id de partida inteiro). O corpo da requisição é limitado a 4 KB |
| Exposição de dados fora do escopo | A API só exibe partidas do conjunto de teste; pedir uma partida do treino devolve "não encontrada" |
| Vazamento de detalhes internos | Modo debug desligado e mensagens de erro genéricas, sem rastro de pilha |
| Chamadas de outras origens | CORS restrito à origem do front-end |
| Injeção de conteúdo no front-end | A página monta a tela com `textContent`, sem `innerHTML`, e tem uma política de segurança de conteúdo (CSP) que só permite scripts e estilos do próprio site e conexões com a API |
| Dependências vulneráveis | Versões fixas em `api/requirements.txt` e `requirements-dev.txt`, incluindo as dependências transitivas |
| Modelo pior em produção | O PyTest com o *golden dataset* reprova um modelo abaixo da acurácia mínima, a cada push |
| Tráfego | A API de desenvolvimento escuta só em `127.0.0.1`. Em produção, ela deve ficar atrás de HTTPS/TLS e de um servidor WSGI |

## Créditos

- Dados: *Chess Game Dataset (Lichess)*, por datasnaek, licença CC0.
- A biblioteca `python-chess` (GPL-3) é usada para reproduzir os lances e contar o material.

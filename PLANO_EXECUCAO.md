# Vascout — Plano de Execução e Especificação de Features

> Dashboard de análise estatística e scouting de jogadores de futebol em Python, utilizando bases de dados públicas e ponderação por força das ligas.

---

## 1. Visão Geral do Projeto

O **Vascout** é uma ferramenta de scouting orientada a dados projetada para identificar, ranquear e comparar jogadores de futebol em diferentes campeonatos. O diferencial central do sistema é a **normalização contextual**: além das estatísticas brutas por 90 minutos, o desempenho de cada atleta pode ser ponderado por um **Índice de Força da Liga (League Strength Index)**, permitindo comparações mais justas entre ligas de níveis técnicos distintos (ex.: Brasileirão Série A vs. Campeonato Argentino vs. Liga Portugal vs. Série B).

### Identidade Visual (baseada nos layouts de referência)
- **Paleta:** Preto (`#111111`), Branco (`#FFFFFF`), Cinza claro de fundo (`#F4F5F7`) e Vermelho Cruzmaltino (`#C8102E`) como cor de destaque/ação.
- **Estilo:** Barra superior escura com marca **Vascout**, sidebar escura fixa à esquerda, área principal em cards brancos com bordas arredondadas, sombras sutis, barras de progresso horizontais inline nas tabelas e gráficos de radar (aranha) com sobreposição de média da liga.

---

## 2. Arquitetura e Stack Tecnológica (Python)

Para atingir fidelidade visual próxima aos mockups mantendo o projeto 100% em Python:

| Camada | Tecnologia Recomendada | Alternativa | Justificativa |
| :--- | :--- | :--- | :--- |
| **Interface Web / Dashboard** | **Plotly Dash** + `dash-mantine-components` | Streamlit | Dash oferece controle total de layout/CSS para replicar fielmente sidebar fixa, topbar, cards, abas e tabelas estilizadas dos mockups. |
| **Tabelas Interativas** | `dash-ag-grid` | `dash_table` | Suporta ordenação, busca, badges coloridos, escudos de clubes e barras de progresso inline nas células. |
| **Gráficos (Radar, Evolução)** | **Plotly** (`graph_objects`) | Altair / ECharts | Gráficos interativos nativos de radar (com sobreposição da média do campeonato) e linha/área para evolução temporal. |
| **Processamento de Dados** | **Pandas** + **NumPy** + **SciPy** | Polars | Cálculo de métricas por 90 min, percentis, z-scores, similaridade (cosseno/euclidiana) e ponderação por liga. |
| **Banco de Dados Local** | **DuckDB** ou **SQLite** | Arquivos Parquet | Armazenamento local rápido para cachear dados coletados, evitar bloqueios por rate-limit nas fontes públicas e permitir consultas instantâneas. |
| **Coleta de Dados (ETL)** | `soccerdata` + scripts custom (`httpx`/`BeautifulSoup`) | CSV manual | Interface padronizada para FBref/Understat + flexibilidade para importar bases do Transfermarkt e planilhas próprias. |
| **Empacotamento (Opcional)** | `pywebview` ou execução local via navegador | Docker | Permite abrir o dashboard como um aplicativo desktop no Windows, se desejado. |

### Estrutura de Pastas Proposta

```text
Vascout/
├── app.py                     # Ponto de entrada da aplicação Dash
├── config/
│   ├── positions.yaml         # Definição de métricas e pesos por posição (GL, ZG, LT, VOL, MEI, PT, CT)
│   └── leagues.yaml           # Ranking de ligas, coeficientes de força e mapeamento de IDs
├── data/
│   ├── raw/                   # Dados brutos baixados (CSV/Parquet)
│   ├── processed/             # Base consolidada e padronizada
│   └── vascout.db             # Banco local (SQLite/DuckDB)
├── etl/
│   ├── fbref_collector.py     # Coleta de estatísticas avançadas (FBref / soccerdata)
│   ├── transfermarkt_sync.py  # Metadados (idade, altura, valor de mercado, contrato, foto)
│   ├── league_rankings.py     # Atualização/importação do índice de força das ligas
│   └── pipeline.py            # Orquestrador de limpeza, merge e cálculo de notas
├── analytics/
│   ├── metrics.py             # Normalização per-90, percentis e indicadores compostos
│   ├── scoring.py             # Cálculo da Nota Geral (0–10) e Nota Ponderada pela Liga
│   ├── insights.py            # Geração automática de textos de insight ("Insights da Comparação")
│   └── similarity.py          # Busca de jogadores similares (scouting de reposição)
├── ui/
│   ├── assets/                # CSS customizado, logos Vascout, ícones e escudos
│   ├── components/            # Componentes reutilizáveis (sidebar, topbar, KPI cards, radar, tabelas)
│   └── pages/                 # Telas: Lista/Planilha, Perfil, Comparação H2H, Ranking, Base de Dados
└── requirements.txt
```

---

## 3. Fontes de Dados Públicas e Estratégia de Coleta

Trabalhar com dados públicos de futebol exige resiliência (evitar scraping excessivo e manter cache local). A estratégia combina fontes complementares:

### 3.1 Estatísticas de Desempenho
1. **SofaScore (coleta estruturada com cache local e rate-limit):**
   - **Pontos fortes:** É a fonte pública que mais se aproxima 1-para-1 das categorias detalhadas do projeto (gols por parte do corpo/região, grandes chances criadas/perdidas, passes no próprio campo vs. terço final, driblado por jogo, erros que levaram a finalização/gol, duelos no chão/aéreos, perda de posse, cartões por 2º amarelo).
   - **Cobertura:** Praticamente todas as ligas globais e sul-americanas (incluindo Série A, Série B, Libertadores, Sul-Americana, Liga Argentina, Liga Portugal, ligas europeias).
2. **FBref (via `soccerdata` / coleta com cache):**
   - **Pontos fortes:** Métricas avançadas complementares (xG, xA, passes progressivos, ações criadoras de chute, PSxG para goleiros) e excelente base histórica por temporada.
   - **Cobertura:** Top 5 ligas europeias + Brasileirão Série A, Liga Argentina, Liga Portugal, Eredivisie, Championship, MLS, Liga MX, entre outras.
3. **Transfermarkt Public Datasets (GitHub / Kaggle):**
   - **Pontos fortes:** Dados cadastrais confiáveis sem necessidade de scraping constante — data de nascimento, altura, pé dominante, nacionalidade, clube atual, valor de mercado e **data de fim de contrato** (essencial para scout de oportunidades).
4. **StatsBomb Open Data (`statsbombpy`) — Apoio para Desenvolvimento:**
   - Base 100% aberta e estável para testes automatizados e validação do pipeline sem depender de requisições externas.
5. **Importação Manual (CSV / Excel):**
   - Suporte na tela **Base de Dados** para importar planilhas externas (ex.: exportações de tracking físico como SkillCorner/GPS, Wyscout/InStat ou ligas menores) seguindo um template padrão.

### 3.2 Ranking de Ligas — Global Football Rankings (GFR)
Para nivelar e equiparar o desempenho de jogadores que atuam em ligas diferentes, o sistema usará como referência principal o **[Global Football Rankings (GFR) — Men's League Rankings](https://globalfootballrankings.com/rankings/leagues/men)** (baseado no Opta Power Rankings agregado por campeonato):
- **Coleta e cache (`etl/league_rankings.py`):** Extração automatizada da tabela oficial do GFR (posição no ranking global, nome da liga, país e **Rating GFR** na escala 0–100), com armazenamento local no banco e botão de atualização sob demanda na tela **Base de Dados**.
- **Normalização do Índice de Força (`Indice_Liga`):**
  - Cada liga recebe um fator relativo à liga nº 1 do ranking (ex.: `Indice_Liga = Rating_GFR_Liga / Rating_GFR_Max`, resultando em uma escala de `0.00` a `1.00`, onde a Premier League = `1.00`), mantendo também o **Rating GFR bruto** e a **posição global** visíveis nos badges da interface.
- **Flexibilidade:** A tabela importada do GFR poderá ser sobrescrita/ajustada manualmente na tela **Base de Dados** para ligas secundárias ou testes de sensibilidade.

### 3.3 Modelo de Dados do Jogador (8 Categorias de Atributos)

Todos os jogadores cadastrados no banco seguirão o dicionário padronizado abaixo, separado exatamente em **8 categorias** (usado no banco de dados, na ficha completa do Perfil, na Comparação Lado a Lado e no seletor de colunas da Planilha):

| Categoria | Campos / Métricas | Fonte Principal |
| :--- | :--- | :--- |
| **1. DADOS** | Nome, Nacionalidade, Idade, Pé dominante, Altura, Posição, Clube, Data de fim de Contrato, Valor | Transfermarkt + SofaScore / FBref |
| **2. PARTIDAS** | Jogos, Jogos como titular, Minutos por jogo, Total de minutos jogados | SofaScore / FBref |
| **3. DESEMPENHO DE CORRIDA (por 90)** | Distância percorrida, Número de sprints, Velocidade máxima | **Importação CSV / Ligas com tracking público** *(ver nota abaixo)* |
| **4. ATACANDO** | Gols, Gols esperados (xG), Frequência de gols (em minutos), Gols por partida, Finalizações, Chutes certos por jogo, Grandes chances perdidas, Conversão de gols, Gols de falta, Eficácia de gols de falta, Gols de dentro da área, Gols de fora da área, Gols de cabeça, Gols com a perna esquerda, Gols com a perna direita, Pênalti sofrido | SofaScore + FBref |
| **5. PASSE** | Assistências, Assistências Esperadas (xA), Ações com a bola, Grandes chances criadas, Passes decisivos, Passes certos, Passes no próprio campo, Passes certos no terço final, Bolas longas (certos), Passes tensos certos, Cruzamentos certos | SofaScore + FBref |
| **6. DEFENDENDO** | Jogos sem sofrer gols, Interceptações, Desarmes por jogo, Bolas recuperadas no ataque, Bolas recuperadas por jogo, Driblado por jogo, Cortes por jogo, Chutes bloqueados por jogo, Erros que levaram à finalização, Erros que levaram ao gol, Pênaltis cometidos | SofaScore + FBref |
| **7. OUTROS (por partida)** | Dribles certos, Disputas de bola vencidas, Duelos ganhos pelo chão, Duelos aéreos ganhos, Perda da posse de bola, Faltas por jogo, Faltas sofridas, Impedimentos | SofaScore + FBref |
| **8. CARTÕES** | Amarelo, Vermelho (2 amarelos), Vermelho | SofaScore + FBref |

> [!NOTE]
> **Disponibilidade de Dados Físicos (`DESEMPENHO DE CORRIDA`):** Dados de tracking óptico/GPS (distância percorrida, sprints e velocidade máxima) costumam ser proprietários (SkillCorner, TRACAB, Second Spectrum) e não existem em APIs públicas gratuitas para a maioria das ligas (há exceções pontuais como Bundesliga e competições UEFA). O schema e a interface do **Vascout** já nascerão com essa categoria nativa: quando a liga não publicar dados físicos, os campos aparecerão como `—` (sem quebrar a nota do jogador), e o usuário poderá preenchê-los via **importação CSV** ou enriquecimento automático onde houver fonte pública.

---

## 4. Motor Estatístico e Ponderação por Liga

### 4.1 Regras de Normalização
- **Filtro mínimo de minutagem:** Configurável na interface (padrão: `>= 450` ou `>= 600` minutos no período) para evitar distorções de jogadores com poucos jogos.
- **Métricas por 90 minutos (`/90`):** Todas as contagens (gols, xG, finalizações, desarmes, passes progressivos) são convertidas para taxa por 90 minutos; métricas de eficiência (Defesas %, Duelos Aéreos %, Passes Certos %) permanecem em percentual.

### 4.2 Templates de Métricas por Posição (7 grupos do layout)
Cada posição no menu lateral terá seus próprios **5 eixos de radar**, **colunas da planilha** e **pesos de nota**:

| Código | Posição | Eixos do Radar / Blocos de Atributos (Exemplo) |
| :--- | :--- | :--- |
| **GL** | Goleiro | Defesas (%), Reflexos (PSxG-GA), Jogo Aéreo (Cruzamentos interceptados), Distribuição (Passes longos %), Reposição / Ações fora da área |
| **ZG** | Zagueiro | Duelos Defensivos, Jogo Aéreo (%), Interceptações/Cortes, Construção (Passes progressivos), Segurança (Erros/Faltas) |
| **LT** | Lateral | Apoio Ofensivo (Cruzamentos/xA), Progressão (Conduções/Passes), Duelos Defensivos, Recuperações/Interceptações, Volume Físico/Participação |
| **VOL** | Volante | Desarmes & Pressão, Interceptações, Passe Seguro (%), Progressão de Jogo, Duelos Aéreos/Físicos |
| **MEI** | Meia | Criação (xA / Passes-chave), Progressão (Passes/Conduções), Chegada na Área (Gols/xG), Dribles/Retenção, Trabalho Defensivo |
| **PT** | Ponta | Drible & 1v1, Criação (xA / Cruzamentos), Finalização (Gols/xG), Progressão com Bola, Pressão Alta |
| **CT** | Centroavante | Gols/90, xG/90, Finalizações/90, Duelos Aéreos (%), Participações em Gols / Pivô (xA + Assistências) |

### 4.3 Cálculo da Nota Geral e Nivelamento pelo Ranking GFR
1. **Percentil na Posição (`P_i`):** Para cada métrica `i` da posição, calcula-se o percentil do jogador (0 a 100) dentro da sua liga (ou conjunto filtrado).
2. **Nota Bruta da Liga (escala 0–10):** Média ponderada dos percentis dos 5 blocos da posição, mapeada para uma escala intuitiva de scout (ex.: `5.0` a `9.5`).
3. **Nivelamento / Equiparação entre Ligas via GFR:**
   - **Nota Ponderada (GFR):** Ajusta a nota bruta pelo `Indice_Liga` derivado do GFR usando um parâmetro de intensidade `α` calibrável na interface (ex.: `Nota_Ponderada = Nota_Bruta * ((1 - α) + α * Indice_Liga)`).
   - **Equiparação de Métricas Volumétricas (Modo Nivelado):** Ao ativar o modo **"Equiparado por Liga (GFR)"**, métricas de produção ofensiva/defensiva comparadas entre ligas diferentes (ex.: `Gols/90`, `xG/90`, `xA/90`, `Passes decisivos/90`, `Duelos ganhos`) podem ser projetadas para uma **liga-base de referência** (ex.: *Brasileirão Série A* ou *Premier League*) via razão de força `Rating_GFR_Origem / Rating_GFR_Alvo`, ajudando o scout a estimar como o desempenho de um jogador se traduziria na liga-alvo.
   - Na interface, o scout alterna em 1 clique entre **"Dados Brutos (na Liga)"** e **"Nivelado pelo GFR"** (com selo do Rating GFR de cada liga sempre visível).

---

## 5. Especificação de Telas e Features (Unificando os 3 Layouts)

Para unir a navegação dos 3 mockups sem poluição visual, teremos uma **Sidebar fixa** com duas seções:
- **Navegação Global:** `Início / Ranking`, `Jogadores (por Posição)`, `Comparação H2H`, `Planejador de Elenco`, `Análises (Scout Finder)`, `Base de Dados`.
- **Atalho Rápido de Posições (quando em Jogadores/Perfil):** `GL`, `ZG`, `LT`, `VOL`, `MEI`, `PT`, `CT`, `COMP`.

### Tela 1 — Lista de Jogadores / Planilha & Listas de Scout (Layout 2)
- **Filtros globais no topo:** Posição, Período/Temporada, Competição (ou Múltiplas Ligas), Faixa de Idade, Minutagem mínima, **Lista Personalizada (Shortlist)** e Toggle de Ponderação de Liga.
- **Abas internas:** `Planilha` | `Comparação` | `Perfil`.
- **Gestão de Listas Personalizadas (Shortlists):**
  - Criar, renomear e excluir listas próprias de scouting (ex.: *"Alvos Janela Meio de Ano"*, *"Laterais Sub-23"*, *"Pré-Contrato"*), salvas no banco local (`SQLite`/`DuckDB`).
  - Botão de ação rápida **`+ Lista`** em cada jogador (disponível na Planilha, Perfil, Comparação e Planejador) para adicionar/remover o atleta de uma ou mais listas, com opção de nota/observação de scout.
  - Selecionar qualquer lista no topo carrega os jogadores dela diretamente na **visão de Planilha** (com todos os KPIs, ordenação, categorias de métricas, barras inline e exportação CSV/Excel).
- **Linha de KPIs agregados da posição (ou da lista selecionada):** Ex.: *Jogadores analisados*, *Nota média*, e 3 métricas-chave médias daquela posição (para GL: Defesas% média, Clean Sheets média, Gols sofridos média).
- **Tabela interativa (AgGrid):**
  - Colunas padrão: Jogador (com foto), Idade, Clube (com escudo), Liga, Jogos, Min, **Nota** (badge destacado), e métricas principais da posição com **barras de progresso horizontais inline**.
  - **Seletor de categorias de colunas:** Permite alternar ou expandir rapidamente grupos da tabela (`Partidas`, `Corrida`, `Atacando`, `Passe`, `Defendendo`, `Outros`, `Cartões`).
  - Clicar em um jogador destaca a linha e permite abrir diretamente a aba **Perfil**, enviar para **Comparação** ou adicionar a uma **Lista**.

### Tela 2 — Perfil do Jogador & Comparativo na Posição (Layout 1)
- **Card do Jogador (`DADOS`):** Foto, Nome, Posição, Bandeira/Nacionalidade, Idade, Altura, Pé dominante, Clube (marca d'água do escudo), **Valor** (valor de mercado) e **Data de fim de Contrato** (com alerta visual quando faltar menos de 6 meses para pré-contrato).
- **KPIs de Destaque:**
  - `Nota Geral` (com variação/delta em relação à temporada/período anterior).
  - `Ranking na Posição` (ex.: `3º / 24` no filtro atual).
  - `Evolução da Nota` (gráfico de linha/área mensal ou por temporada).
- **Perfil de Atributos (Radar):** Gráfico aranha de 5 eixos com tooltip detalhado (valor bruto + percentil).
- **Estatísticas Completas por Categoria (Accordion / Abas):** Painel detalhado abaixo do resumo exibindo todos os campos das categorias `Partidas`, `Desempenho de Corrida (por 90)`, `Atacando`, `Passe`, `Defendendo`, `Outros (por partida)` e `Cartões`, com barra de percentil relativa à posição/liga.
- **Comparativo Rápido na Posição:** Mini-tabela com o jogador selecionado em destaque + os 3–5 jogadores mais próximos no ranking ou mais similares, com barras de progresso inline.
- **Insights Automáticos:** Caixa inferior que gera texto objetivo baseado nos dados (ex.: *"Jogador X apresenta a 3ª melhor nota entre os goleiros analisados, com destaque em distribuição (80%) e defesas (78%)."*).

### Tela 3 — Comparação Lado a Lado / Head-to-Head (Layout 3)
- **Seletores:** Filtro de posição + busca para selecionar **2 ou 3 jogadores simultaneamente** (ex.: *Pedro Raul vs. Vegetti vs. Calleri*), mesmo atuando em ligas diferentes.
- **Cards de Cabeçalho:** Foto, Nome, Clube (com escudo), Posição, Idade, Pé dominante, Altura, Valor, Fim de contrato e Liga (com selo do peso da liga).
- **Matriz Comparativa de Métricas (com filtro por Categoria):**
  - Permite ver o **Resumo da Posição** ou expandir qualquer uma das categorias (`Partidas`, `Desempenho de Corrida`, `Atacando`, `Passe`, `Defendendo`, `Outros`, `Cartões`).
  - **Destaque automático em verde** na célula do jogador com o melhor desempenho em cada linha (respeitando métricas invertidas como *Erros*, *Driblado por jogo*, *Perda de posse* e *Cartões*, onde menor = melhor).
- **Radares "Desempenho vs. Média do Campeonato":**
  - Um gráfico de radar para cada jogador selecionado, sobrepondo o polígono do jogador (vermelho) sobre o polígono tracejado cinza da **média do campeonato** em métricas `/90`.

### Tela 4 — Planejador de Elenco & Busca de Substitutos *(inspirado no Planejador de Elencos · Simonetti Stats)*
- **Seleção de Clube e Cenários:** O usuário escolhe qualquer clube da base (ex.: Vasco da Gama) e visualiza o elenco completo organizado por posição (com alternância entre **Visão de Profundidade por Posição** e **Campinho Tático** — ex.: 4-3-3 / 4-2-3-1). Suporta salvar múltiplos cenários no banco local (ex.: *"Elenco 2027 — Cenário Base"*).
- **Decisões por Jogador do Elenco:** Para cada atleta listado, um seletor rápido de status com cores distintas:
  - `Fica` (verde — permanece no elenco planejado)
  - `Vende` (azul/dourado — negociável, entra como receita estimada pelo campo `Valor`)
  - `Empresta` (amarelo — sai por empréstimo)
  - `Libera` (vermelho — dispensa / não renovação de contrato)
- **Adicionar Jogadores ao Planejador:** Busca integrada à base inteira (ou importação direta de uma **Lista de Scout**) para incluir possíveis reforços no elenco planejado com status `Contratação / Alvo`.
- **Botão "Procurar Substituto" em cada jogador:**
  - Presente em cada card/linha de jogador do elenco (especialmente útil para atletas marcados como `Vende`, `Empresta`, `Libera` ou em fim de contrato).
  - Ao clicar, abre um painel lateral / modal com o **Ranking de Substitutos Recomendados** na mesma posição, combinando **similaridade estatística** (distância de cosseno nos atributos normalizados) + **Nota Ponderada pela Liga**.
  - Inclui filtros rápidos no painel (idade máxima, valor de mercado máximo, contrato vencendo, ligas) e ações de 1 clique: **Comparar H2H com o titular**, **Adicionar ao Planejador** ou **Salvar em uma Lista**.
- **Resumo Executivo do Planejamento (KPIs no topo):** Total de jogadores que ficam vs. saídas vs. reforços, mapa de carências por posição, média de idade do elenco resultante, alertas de fim de contrato e saldo estimado de valor de mercado (`Vendas` vs. `Contratações`).

### Tela 5 — Ranking Geral & Análises (Scout Finder)
- **Gráfico de Dispersão (Scatter Plot Interativo):** O usuário escolhe eixo X e eixo Y (ex.: `xG/90` vs `Gols/90`, ou `Idade` vs `Nota Ponderada`) com quadrantes de destaque para encontrar outliers e jogadores subvalorizados.
- **Jogadores Similares ("Encontrar substituto"):** Versão em tela cheia do motor de similaridade usado no Planejador, permitindo escolher qualquer jogador da base como referência e explorar os top 15 atletas mais parecidos em todas as ligas.

### Tela 6 — Base de Dados & Ranking de Ligas (GFR)
- **Status das Coletas:** Data da última atualização de cada liga/fonte e botão para rodar atualização (ou status do cache local).
- **Sincronização e Editor do Ranking GFR:** Tabela alimentada pelo **Global Football Rankings (GFR)** com botão **"Atualizar Ranking GFR"**, seleção da **Liga-Base de referência** para equiparação (ex.: Brasileirão Série A) e ajuste fino do fator de ponderação (`α`), recalculando as notas imediatamente.
- **Importação/Exportação:** Upload de CSV externo e exportação de relatório/shortlist filtrada em CSV/Excel (e futuramente PDF).

---

## 6. Roadmap de Execução em Fases

### Fase 1 — Fundação, Dados e Motor de Cálculo (MVP de Dados) ✅
- [x] Inicializar ambiente Python (`venv`, `requirements.txt`) e estrutura de pastas.
- [x] Definir `config/positions.yaml` (métricas e pesos das 7 posições), `config/schema.yaml` (8 categorias) e `config/leagues.yaml` (tabela inicial de força das ligas GFR).
- [x] Implementar coletor ao vivo do **Global Football Rankings (GFR)** (`etl/league_rankings.py`) e importador CSV (`etl/csv_importer.py`) com salvamento em banco local SQLite (`data/vascout.db`).
- [x] Criar pipeline de normalização `/90`, cálculo de percentis, `Nota Geral`, `Nota Ponderada (GFR)`, nivelamento entre ligas, insights automáticos e motor de similaridade.
- [x] Criar dataset inicial realista (62 atletas × 2 temporadas = 124 registros nas 9 ligas e 7 posições) + suíte de testes automatizados (`pytest`).

### Fase 2 — Identidade Visual e Telas Principais (MVP Visual) ✅
- [x] Montar shell da aplicação em **Plotly Dash** com tema visual **Vascout** (`ui/assets/vascout.css` — topbar, sidebar escura com as 7 posições, cards brancos, paleta preto/branco/vermelho).
- [x] Implementar **Tela 1 — Lista de Jogadores (Planilha)** (`ui/pages/planilha.py`) com KPIs por posição, filtros globais, seletor de categorias de colunas, gestão de **Listas de Scout** e tabela AgGrid.
- [x] Implementar **Tela 2 — Perfil do Jogador** (`ui/pages/perfil.py`) com card cadastral (`DADOS` + alerta de contrato + `Valor`), KPIs, radar de 5 eixos, evolução da nota por temporada, mini-comparativo com barras inline, ficha completa das 8 categorias e insights automáticos.

### Fase 3 — Comparação Head-to-Head, Listas de Scout e Ponderação Interativa ✅
- [x] Implementar **Tela 3 — Comparação Lado a Lado (2 a 3 jogadores)** (`ui/pages/comparacao.py`) com filtro por categoria, destaque automático em verde e radares vs. média.
- [x] Implementar **Listas Personalizadas de Scout (Shortlists)** persistidas no banco local, com adição rápida de jogadores e visualização completa na **Planilha**.
- [x] Adicionar toggle global **Nota Bruta vs. Nota Ponderada (GFR)** e **Nivelar Métricas (/90)** refletindo em todas as telas.
- [x] Implementar **Tela 6 — Base de Dados & GFR** (`ui/pages/base_dados.py`) com sincronização ao vivo do GFR, slider de calibração `α`, upload CSV/Excel e exportação CSV.

### Fase 4 — Planejador de Elenco, Inteligência de Scout e Dados Reais ✅
- [x] Implementar motor de similaridade (`analytics/similarity.py`) e **Tela 4 — Planejador de Elenco** (`ui/pages/planejador.py` — seleção de clube, cenários salvos, decisões `Fica`/`Vende`/`Empresta`/`Libera`/`Alvo`, resumo financeiro/etário e botão **Procurar Substituto** por jogador).
- [x] Implementar **Tela 5 — Análises** (`ui/pages/analises.py` — Scatter Plot configurável + Buscador de Jogadores Similares).
- [x] Conectar coleta de dados reais de 2026 (`etl/apifootball_collector.py`, `etl/transfermarkt_enrichment.py`, botão de coleta + limpeza de seed na tela **Base / GFR**).

---

## 7. Decisões Confirmadas

1. **Framework Python:** **Plotly Dash** (`dash`, `dash-mantine-components`, `dash-ag-grid`, `plotly`) — visual fiel aos mockups do Vascout.
2. **Ligas Prioritárias na Fase 1:** **América do Sul + Europa Principal** (Brasileirão Série A, Brasileirão Série B, Liga Argentina, Liga Portugal, Premier League, La Liga, Serie A ITA, Bundesliga e Ligue 1).
3. **Evolução da Nota:** **Por temporada** na Fase 1 (evolução mês a mês via logs de partidas planejada para iteração posterior).

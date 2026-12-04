# BraScout — Football Scouting & Analytics

Dashboard de scouting e análise estatística de jogadores, clubes e ligas de futebol em Python (**Plotly Dash**), com nivelamento contextual de desempenho baseado no **[Global Football Rankings (GFR)](https://globalfootballrankings.com/rankings/leagues/men)**.

## Funcionalidades Principais
- **Planilha Interativa & Listas de Scout (Shortlists):** Tabela AG Grid com filtros de posição, temporada, competições, minutagem mínima, 8 categorias estatísticas, listas personalizadas salvas em SQLite e links rápidos (`↗`) direto nas células.
- **Perfil do Jogador:** Raio-X completo com card de dados (`Valor`, `Fim de Contrato` com alerta, altura, pé, foto), radar de 5 eixos com legenda, evolução da nota, mini-comparativo, insights automáticos e ficha das 8 categorias.
- **Comparação Cara a Cara:** Compara 2 ou 3 jogadores lado a lado com destaque automático em verde e radares individuais vs. média da posição.
- **Clubes (4 sub-páginas):** Página inicial de clubes + menu contextual ao abrir um clube (**Visão Geral**, **Elenco** com identificação `🌱 Base`, **Planejador de Elenco** com decisões `Fica`/`Vende`/`Empresta`/`Libera`/`Alvo` + **Procurar Substituto**, e **Análises** do clube vs. média da liga).
- **Ligas & Ranking Mundial (GFR):** Top 10 ligas com logos clicáveis, tabela completa do GFR, classificação atualizada, resultados recentes e destaques da liga.
- **Análises (Scout Finder):** Mapa de dispersão configurável e buscador de jogadores similares por distância de cosseno.
- **Atualização Automática Diária:** Sincronização 1x/dia em background (GFR ao vivo + ESPN 2026 + enriquecimento Transfermarkt via Kaggle com matching rigoroso).

## Como Executar Localmente
1. Crie e ative o ambiente virtual:
   ```powershell
   python -m venv venv
   .\venv\Scripts\pip.exe install -r requirements.txt
   ```
2. *(Opcional)* Copie `.env.example` para `.env` e preencha suas chaves gratuitas (`API_FOOTBALL_KEY` e `KAGGLE_API_TOKEN`).
3. Execute o dashboard (ou dê dois cliques em `iniciar_brascout.bat`):
   ```powershell
   .\venv\Scripts\python.exe app.py
   ```
4. Acesse **http://127.0.0.1:8050**.

## Testes
```powershell
.\venv\Scripts\pytest.exe -v
```

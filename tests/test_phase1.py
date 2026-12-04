from __future__ import annotations

from pathlib import Path

from analytics.insights import generate_player_insight
from analytics.metrics import apply_gfr_leveling
from analytics.scoring import compute_position_scores
from analytics.similarity import find_similar_players
from config.loader import load_positions, load_schema
from db.database import Database
from etl.pipeline import run_initial_pipeline


def _make_temp_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "test_vascout.db")
    run_initial_pipeline(db=db, try_live_gfr=False)
    return db


def test_schema_has_all_8_categories_and_valor():
    schema = load_schema()
    expected = {"dados", "partidas", "corrida", "atacando", "passe", "defendendo", "outros", "cartoes"}
    assert set(schema["categories"].keys()) == expected
    assert "valor_mercado_eur" in schema["categories"]["dados"]["fields"]
    assert "fim_contrato" in schema["categories"]["dados"]["fields"]


def test_pipeline_populates_all_positions_and_leagues(tmp_path: Path):
    db = _make_temp_db(tmp_path)
    leagues = db.get_leagues_df()
    assert len(leagues) >= 12
    assert leagues.iloc[0]["indice_liga"] == 1.0

    players_2026 = db.get_players_df(temporada="2026")
    assert len(players_2026) >= 50
    assert set(players_2026["posicao"].unique()) == set(load_positions().keys())
    assert {"2024", "2025", "2026"}.issubset(set(db.get_players_df()["temporada"].unique()))


def test_scoring_and_gfr_leveling(tmp_path: Path):
    db = _make_temp_db(tmp_path)
    df_2025 = db.get_players_df(temporada="2025")
    scored = compute_position_scores(df_2025, alpha=0.35)

    assert {"nota_bruta", "nota_ponderada", "ranking_posicao", "gols_90", "xg_90"}.issubset(scored.columns)
    assert scored["nota_ponderada"].between(4.5, 9.8).all()

    # Nivelamento para o Brasileirão (BRA_1) deve escalar Premier League para cima e Série B para baixo
    bra_rating = float(db.get_leagues_df().set_index("liga_id").loc["BRA_1", "gfr_rating"])
    leveled = apply_gfr_leveling(scored, reference_gfr_rating=bra_rating)
    eng_ratio = leveled.loc[leveled["liga_id"] == "ENG_1", "gfr_level_ratio"].iloc[0]
    bra2_ratio = leveled.loc[leveled["liga_id"] == "BRA_2", "gfr_level_ratio"].iloc[0]
    assert eng_ratio > 1.0
    assert bra2_ratio < 1.0


def test_insight_and_similarity_finder(tmp_path: Path):
    db = _make_temp_db(tmp_path)
    scored = compute_position_scores(db.get_players_df(temporada="2025"))

    vegetti = scored[scored["player_id"] == "pablo_vegetti"].iloc[0]
    insight = generate_player_insight(vegetti, scored, use_weighted=True)
    assert "Pablo Vegetti" in insight
    assert "centroavantes" in insight

    replacements = find_similar_players(
        scored, target_player_id="pablo_vegetti", top_n=5, max_age=33
    )
    assert not replacements.empty
    assert "pablo_vegetti" not in replacements["player_id"].values
    assert (replacements["posicao"] == "CT").all()
    assert (replacements["idade"] <= 33).all()
    assert replacements["similaridade_pct"].between(0.0, 100.0).all()


def test_shortlists_and_squad_planner_crud(tmp_path: Path):
    db = _make_temp_db(tmp_path)

    # Shortlists
    sl_id = db.create_shortlist("Alvos Centroavante", "Possíveis substitutos do Vegetti")
    db.add_player_to_shortlist(sl_id, "adrian_martinez", "Ótimo custo-benefício")
    db.add_player_to_shortlist(sl_id, "jonathan_calleri", "Experiência no Brasileirão")
    sl_df = db.get_players_df(temporada="2025", shortlist_id=sl_id)
    assert set(sl_df["player_id"]) == {"adrian_martinez", "jonathan_calleri"}

    # Planejador de Elenco
    plan_id = db.create_squad_plan("Vasco 2027 Base", "Vasco da Gama", "4-3-3")
    db.set_squad_plan_item(plan_id, "leo_jardim", "Fica")
    db.set_squad_plan_item(plan_id, "pablo_vegetti", "Libera", "Fim de contrato")
    db.set_squad_plan_item(plan_id, "adrian_martinez", "Alvo", "Substituto principal")
    items = {i["player_id"]: i["status"] for i in db.get_squad_plan_items(plan_id)}
    assert items == {
        "leo_jardim": "Fica",
        "pablo_vegetti": "Libera",
        "adrian_martinez": "Alvo",
    }

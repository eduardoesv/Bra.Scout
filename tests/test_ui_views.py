from __future__ import annotations

import app as vascout_app


def _call_render(tab: str, **overrides):
    defaults = dict(
        pos_code="CT",
        tab=tab,
        temporada="2026",
        league_ids=[],
        min_minutes=450,
        gfr_weighted_check=["weighted"],
        gfr_level_check=["level_metrics"],
        ref_liga_id="BRA_1",
        selected_pid="pablo_vegetti",
        shortlist_id=None,
        category_group="resumo",
        shortlist_feedback="",
        _sl_version=0,
        h2h_players=["pablo_vegetti", "pedro_raul", "jonathan_calleri"],
        h2h_category="resumo",
        planner_club="Vasco da Gama",
        club_subtab="overview",
        club_home_filters={"search": "", "liga": "ALL", "sort": "valor"},
        club_squad_cat="resumo",
        club_show_youth=True,
        planner_plan_id=vascout_app.db.list_squad_plans()[0]["id"],
        _planner_ver=0,
        planner_feedback="",
        planner_sub_pid="pablo_vegetti",
        planner_sub_filters={"max_age": 33, "max_val_m": 15.0},
        planner_add_pos=None,
        pitch_open=True,
        pitch_formation="4-3-3",
        pitch_lineup={},
        pitch_slot="CA",
        pitch_show_backups=True,
        scatter_axes={"x": "xg_90", "y": "gols_90"},
        analises_sim_pid="pablo_vegetti",
        selected_league_id="BRA_1",
        alpha_val=0.35,
        _db_ver=0,
        sync_feedback="",
        upload_feedback="",
        api_feedback="",
    )
    defaults.update(overrides)
    return vascout_app.render_main_view(**defaults)


def test_http_root_returns_200():
    client = vascout_app.server.test_client()
    resp = client.get("/")
    assert resp.status_code == 200


def test_all_screens_render_without_error():
    for tab in ("planilha", "perfil", "h2h", "planner", "ligas", "analises"):
        title, badge, body = _call_render(tab)
        assert title is not None
        assert "GFR" in badge
        assert body is not None
    # Testa Página Inicial de Ligas e Página Inicial de Clubes
    t_home, _b, body_home = _call_render("ligas", selected_league_id=None)
    assert t_home is not None and body_home is not None
    t_ch, _b2, body_ch = _call_render("planner", planner_club=None)
    assert t_ch is not None and body_ch is not None
    # Testa todas as 4 sub-páginas de um clube específico
    for sub in ("overview", "elenco", "planejador", "analises"):
        _ts, _bs, body_s = _call_render("planner", planner_club="Vasco da Gama", club_subtab=sub)
        assert body_s is not None
    # Sidebar na Home de Clubes deve ser vazia; dentro de um clube deve ter os 4 itens
    assert vascout_app.render_contextual_sidebar("planner", "CT", None, "overview", 0) == []
    assert len(vascout_app.render_contextual_sidebar("planner", "CT", "Vasco da Gama", "overview", 0)) >= 5


def test_h2h_with_all_categories():
    for cat in ("resumo", "partidas", "corrida", "atacando", "passe", "defendendo", "outros", "cartoes"):
        _t, _b, body = _call_render("h2h", h2h_category=cat)
        assert body is not None

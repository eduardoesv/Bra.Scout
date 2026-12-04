from __future__ import annotations

from typing import Any

import numpy as np

from db.database import Database


# Base inicial realista (Elenco do Vasco + atletas das 9 ligas prioritárias em todas as 7 posições)
# Permite validar todas as telas, filtros, comparações, planejador de elenco e busca de substitutos offline.
SEED_PLAYERS: list[dict[str, Any]] = [
    # --- GOLEIROS (GL) ---
    {"player_id": "leo_jardim", "nome": "Léo Jardim", "nacionalidade": "BRA", "idade": 30, "pe_dominante": "Direito", "altura_cm": 188, "posicao": "GL", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 7_000_000, "tier": 0.86},
    {"player_id": "daniel_fuzato", "nome": "Daniel Fuzato", "nacionalidade": "BRA", "idade": 28, "pe_dominante": "Direito", "altura_cm": 190, "posicao": "GL", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 1_500_000, "tier": 0.65},
    {"player_id": "everson", "nome": "Everson", "nacionalidade": "BRA", "idade": 35, "pe_dominante": "Direito", "altura_cm": 192, "posicao": "GL", "clube": "Atlético-MG", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 3_000_000, "tier": 0.82},
    {"player_id": "weverton", "nome": "Weverton", "nacionalidade": "BRA", "idade": 37, "pe_dominante": "Direito", "altura_cm": 189, "posicao": "GL", "clube": "Palmeiras", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 2_500_000, "tier": 0.80},
    {"player_id": "rossi", "nome": "Agustín Rossi", "nacionalidade": "ARG", "idade": 30, "pe_dominante": "Direito", "altura_cm": 193, "posicao": "GL", "clube": "Flamengo", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 7_500_000, "tier": 0.84},
    {"player_id": "diogo_costa", "nome": "Diogo Costa", "nacionalidade": "POR", "idade": 26, "pe_dominante": "Direito", "altura_cm": 186, "posicao": "GL", "clube": "FC Porto", "liga_id": "POR_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 40_000_000, "tier": 0.91},
    {"player_id": "rodrigo_rey", "nome": "Rodrigo Rey", "nacionalidade": "ARG", "idade": 34, "pe_dominante": "Direito", "altura_cm": 190, "posicao": "GL", "clube": "Independiente", "liga_id": "ARG_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 2_200_000, "tier": 0.78},
    {"player_id": "david_raya", "nome": "David Raya", "nacionalidade": "ESP", "idade": 30, "pe_dominante": "Direito", "altura_cm": 183, "posicao": "GL", "clube": "Arsenal", "liga_id": "ENG_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 40_000_000, "tier": 0.93},
    {"player_id": "thiago_rodrigues_b", "nome": "Pedro Morisco", "nacionalidade": "BRA", "idade": 22, "pe_dominante": "Direito", "altura_cm": 191, "posicao": "GL", "clube": "Coritiba", "liga_id": "BRA_2", "fim_contrato": "2027-12-31", "valor_mercado_eur": 2_500_000, "tier": 0.79},

    # --- ZAGUEIROS (ZG) ---
    {"player_id": "joao_victor", "nome": "João Victor", "nacionalidade": "BRA", "idade": 27, "pe_dominante": "Direito", "altura_cm": 187, "posicao": "ZG", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2028-12-31", "valor_mercado_eur": 6_500_000, "tier": 0.79},
    {"player_id": "lucas_freitas", "nome": "Lucas Freitas", "nacionalidade": "BRA", "idade": 25, "pe_dominante": "Esquerdo", "altura_cm": 186, "posicao": "ZG", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 2_800_000, "tier": 0.72},
    {"player_id": "mauricio_lemos", "nome": "Mauricio Lemos", "nacionalidade": "URU", "idade": 30, "pe_dominante": "Direito", "altura_cm": 187, "posicao": "ZG", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 2_000_000, "tier": 0.68},
    {"player_id": "gustavo_gomez", "nome": "Gustavo Gómez", "nacionalidade": "PAR", "idade": 32, "pe_dominante": "Direito", "altura_cm": 185, "posicao": "ZG", "clube": "Palmeiras", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 6_000_000, "tier": 0.87},
    {"player_id": "fabricio_bruno", "nome": "Fabrício Bruno", "nacionalidade": "BRA", "idade": 29, "pe_dominante": "Direito", "altura_cm": 192, "posicao": "ZG", "clube": "Cruzeiro", "liga_id": "BRA_1", "fim_contrato": "2028-12-31", "valor_mercado_eur": 8_000_000, "tier": 0.84},
    {"player_id": "valentin_gomez", "nome": "Valentín Gómez", "nacionalidade": "ARG", "idade": 22, "pe_dominante": "Esquerdo", "altura_cm": 181, "posicao": "ZG", "clube": "Vélez Sarsfield", "liga_id": "ARG_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 10_000_000, "tier": 0.88},
    {"player_id": "goncalo_inacio", "nome": "Gonçalo Inácio", "nacionalidade": "POR", "idade": 24, "pe_dominante": "Esquerdo", "altura_cm": 186, "posicao": "ZG", "clube": "Sporting CP", "liga_id": "POR_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 45_000_000, "tier": 0.89},
    {"player_id": "william_saliba", "nome": "William Saliba", "nacionalidade": "FRA", "idade": 24, "pe_dominante": "Direito", "altura_cm": 192, "posicao": "ZG", "clube": "Arsenal", "liga_id": "ENG_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 80_000_000, "tier": 0.94},
    {"player_id": "alessandro_bastoni", "nome": "Alessandro Bastoni", "nacionalidade": "ITA", "idade": 26, "pe_dominante": "Esquerdo", "altura_cm": 190, "posicao": "ZG", "clube": "Inter de Milão", "liga_id": "ITA_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 75_000_000, "tier": 0.92},

    # --- LATERAIS (LT) ---
    {"player_id": "lucas_piton", "nome": "Lucas Piton", "nacionalidade": "BRA", "idade": 25, "pe_dominante": "Esquerdo", "altura_cm": 175, "posicao": "LT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2028-12-31", "valor_mercado_eur": 8_000_000, "tier": 0.85},
    {"player_id": "paulo_henrique", "nome": "Paulo Henrique", "nacionalidade": "BRA", "idade": 29, "pe_dominante": "Direito", "altura_cm": 176, "posicao": "LT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 4_500_000, "tier": 0.81},
    {"player_id": "puma_rodriguez", "nome": "Puma Rodríguez", "nacionalidade": "URU", "idade": 28, "pe_dominante": "Direito", "altura_cm": 182, "posicao": "LT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 2_800_000, "tier": 0.69},
    {"player_id": "piquerez", "nome": "Joaquín Piquerez", "nacionalidade": "URU", "idade": 27, "pe_dominante": "Esquerdo", "altura_cm": 184, "posicao": "LT", "clube": "Palmeiras", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 12_000_000, "tier": 0.86},
    {"player_id": "julio_soler", "nome": "Julio Soler", "nacionalidade": "ARG", "idade": 21, "pe_dominante": "Esquerdo", "altura_cm": 174, "posicao": "LT", "clube": "Lanús", "liga_id": "ARG_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 7_000_000, "tier": 0.82},
    {"player_id": "martim_fernandes", "nome": "Martim Fernandes", "nacionalidade": "POR", "idade": 20, "pe_dominante": "Direito", "altura_cm": 181, "posicao": "LT", "clube": "FC Porto", "liga_id": "POR_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 14_000_000, "tier": 0.83},
    {"player_id": "achraf_hakimi", "nome": "Achraf Hakimi", "nacionalidade": "MAR", "idade": 27, "pe_dominante": "Direito", "altura_cm": 181, "posicao": "LT", "clube": "PSG", "liga_id": "FRA_1", "fim_contrato": "2029-06-30", "valor_mercado_eur": 65_000_000, "tier": 0.93},
    {"player_id": "alejandro_grimaldo", "nome": "Álex Grimaldo", "nacionalidade": "ESP", "idade": 30, "pe_dominante": "Esquerdo", "altura_cm": 171, "posicao": "LT", "clube": "Bayer Leverkusen", "liga_id": "GER_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 40_000_000, "tier": 0.91},

    # --- VOLANTES (VOL) ---
    {"player_id": "hugo_moura", "nome": "Hugo Moura", "nacionalidade": "BRA", "idade": 28, "pe_dominante": "Direito", "altura_cm": 178, "posicao": "VOL", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 4_500_000, "tier": 0.78},
    {"player_id": "mateus_carvalho", "nome": "Mateus Carvalho", "nacionalidade": "BRA", "idade": 24, "pe_dominante": "Direito", "altura_cm": 183, "posicao": "VOL", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 3_500_000, "tier": 0.75},
    {"player_id": "jair", "nome": "Jair", "nacionalidade": "BRA", "idade": 31, "pe_dominante": "Direito", "altura_cm": 182, "posicao": "VOL", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 2_200_000, "tier": 0.71},
    {"player_id": "marlon_freitas", "nome": "Marlon Freitas", "nacionalidade": "BRA", "idade": 30, "pe_dominante": "Direito", "altura_cm": 185, "posicao": "VOL", "clube": "Botafogo", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 6_000_000, "tier": 0.85},
    {"player_id": "anibal_moreno", "nome": "Aníbal Moreno", "nacionalidade": "ARG", "idade": 26, "pe_dominante": "Direito", "altura_cm": 177, "posicao": "VOL", "clube": "Palmeiras", "liga_id": "BRA_1", "fim_contrato": "2028-12-31", "valor_mercado_eur": 11_000_000, "tier": 0.84},
    {"player_id": "alan_varela", "nome": "Alan Varela", "nacionalidade": "ARG", "idade": 24, "pe_dominante": "Direito", "altura_cm": 177, "posicao": "VOL", "clube": "FC Porto", "liga_id": "POR_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 32_000_000, "tier": 0.87},
    {"player_id": "santiago_heze_arg", "nome": "Juan Nardoni", "nacionalidade": "ARG", "idade": 23, "pe_dominante": "Direito", "altura_cm": 180, "posicao": "VOL", "clube": "Racing Club", "liga_id": "ARG_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 9_000_000, "tier": 0.83},
    {"player_id": "martin_zubimendi", "nome": "Martín Zubimendi", "nacionalidade": "ESP", "idade": 26, "pe_dominante": "Direito", "altura_cm": 181, "posicao": "VOL", "clube": "Real Sociedad", "liga_id": "ESP_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 60_000_000, "tier": 0.91},
    {"player_id": "caio_vinicius_b", "nome": "Sebastián Gómez", "nacionalidade": "COL", "idade": 29, "pe_dominante": "Esquerdo", "altura_cm": 174, "posicao": "VOL", "clube": "Coritiba", "liga_id": "BRA_2", "fim_contrato": "2026-12-31", "valor_mercado_eur": 1_800_000, "tier": 0.77},

    # --- MEIAS (MEI) ---
    {"player_id": "philippe_coutinho", "nome": "Philippe Coutinho", "nacionalidade": "BRA", "idade": 33, "pe_dominante": "Direito", "altura_cm": 172, "posicao": "MEI", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-06-30", "valor_mercado_eur": 4_500_000, "tier": 0.81},
    {"player_id": "dimitri_payet", "nome": "Dimitri Payet", "nacionalidade": "FRA", "idade": 38, "pe_dominante": "Direito", "altura_cm": 175, "posicao": "MEI", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-05-05", "valor_mercado_eur": 800_000, "tier": 0.73},
    {"player_id": "rodrigo_garro", "nome": "Rodrigo Garro", "nacionalidade": "ARG", "idade": 28, "pe_dominante": "Esquerdo", "altura_cm": 174, "posicao": "MEI", "clube": "Corinthians", "liga_id": "BRA_1", "fim_contrato": "2028-12-31", "valor_mercado_eur": 14_000_000, "tier": 0.89},
    {"player_id": "alan_patrick", "nome": "Alan Patrick", "nacionalidade": "BRA", "idade": 34, "pe_dominante": "Direito", "altura_cm": 177, "posicao": "MEI", "clube": "Internacional", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 4_000_000, "tier": 0.88},
    {"player_id": "franco_mastantuono", "nome": "Franco Mastantuono", "nacionalidade": "ARG", "idade": 18, "pe_dominante": "Esquerdo", "altura_cm": 177, "posicao": "MEI", "clube": "River Plate", "liga_id": "ARG_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 18_000_000, "tier": 0.86},
    {"player_id": "orkun_kokcu", "nome": "Orkun Kökçü", "nacionalidade": "TUR", "idade": 25, "pe_dominante": "Direito", "altura_cm": 175, "posicao": "MEI", "clube": "Benfica", "liga_id": "POR_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 28_000_000, "tier": 0.87},
    {"player_id": "pedri", "nome": "Pedri", "nacionalidade": "ESP", "idade": 23, "pe_dominante": "Direito", "altura_cm": 174, "posicao": "MEI", "clube": "Barcelona", "liga_id": "ESP_1", "fim_contrato": "2030-06-30", "valor_mercado_eur": 100_000_000, "tier": 0.95},
    {"player_id": "florian_wirtz", "nome": "Florian Wirtz", "nacionalidade": "GER", "idade": 22, "pe_dominante": "Direito", "altura_cm": 177, "posicao": "MEI", "clube": "Bayer Leverkusen", "liga_id": "GER_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 130_000_000, "tier": 0.94},

    # --- PONTAS (PT) ---
    {"player_id": "adson", "nome": "Adson", "nacionalidade": "BRA", "idade": 25, "pe_dominante": "Esquerdo", "altura_cm": 171, "posicao": "PT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 5_000_000, "tier": 0.78},
    {"player_id": "rayan", "nome": "Rayan", "nacionalidade": "BRA", "idade": 19, "pe_dominante": "Esquerdo", "altura_cm": 185, "posicao": "PT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 10_000_000, "tier": 0.80},
    {"player_id": "david_vasco", "nome": "David", "nacionalidade": "BRA", "idade": 30, "pe_dominante": "Direito", "altura_cm": 179, "posicao": "PT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 3_200_000, "tier": 0.74},
    {"player_id": "luiz_henrique", "nome": "Luiz Henrique", "nacionalidade": "BRA", "idade": 25, "pe_dominante": "Esquerdo", "altura_cm": 182, "posicao": "PT", "clube": "Botafogo", "liga_id": "BRA_1", "fim_contrato": "2028-12-31", "valor_mercado_eur": 22_000_000, "tier": 0.90},
    {"player_id": "exequiel_zeballos", "nome": "Exequiel Zeballos", "nacionalidade": "ARG", "idade": 23, "pe_dominante": "Direito", "altura_cm": 170, "posicao": "PT", "clube": "Boca Juniors", "liga_id": "ARG_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 6_500_000, "tier": 0.80},
    {"player_id": "francisco_trincao", "nome": "Francisco Trincão", "nacionalidade": "POR", "idade": 26, "pe_dominante": "Esquerdo", "altura_cm": 184, "posicao": "PT", "clube": "Sporting CP", "liga_id": "POR_1", "fim_contrato": "2027-06-30", "valor_mercado_eur": 30_000_000, "tier": 0.88},
    {"player_id": "lamine_yamal", "nome": "Lamine Yamal", "nacionalidade": "ESP", "idade": 18, "pe_dominante": "Esquerdo", "altura_cm": 180, "posicao": "PT", "clube": "Barcelona", "liga_id": "ESP_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 150_000_000, "tier": 0.96},
    {"player_id": "bradley_barcola", "nome": "Bradley Barcola", "nacionalidade": "FRA", "idade": 23, "pe_dominante": "Direito", "altura_cm": 186, "posicao": "PT", "clube": "PSG", "liga_id": "FRA_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 65_000_000, "tier": 0.89},
    {"player_id": "erick_pulga", "nome": "Erick Pulga", "nacionalidade": "BRA", "idade": 25, "pe_dominante": "Direito", "altura_cm": 173, "posicao": "PT", "clube": "Ceará", "liga_id": "BRA_2", "fim_contrato": "2026-12-31", "valor_mercado_eur": 4_500_000, "tier": 0.86},

    # --- CENTROAVANTES (CT) ---
    {"player_id": "pablo_vegetti", "nome": "Pablo Vegetti", "nacionalidade": "ARG", "idade": 37, "pe_dominante": "Direito", "altura_cm": 187, "posicao": "CT", "clube": "Vasco da Gama", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 1_200_000, "tier": 0.88},
    {"player_id": "pedro_raul", "nome": "Pedro Raul", "nacionalidade": "BRA", "idade": 29, "pe_dominante": "Direito", "altura_cm": 193, "posicao": "CT", "clube": "Ceará", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 2_500_000, "tier": 0.72},
    {"player_id": "jonathan_calleri", "nome": "Jonathan Calleri", "nacionalidade": "ARG", "idade": 32, "pe_dominante": "Direito", "altura_cm": 181, "posicao": "CT", "clube": "São Paulo", "liga_id": "BRA_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 4_500_000, "tier": 0.82},
    {"player_id": "pedro_fla", "nome": "Pedro", "nacionalidade": "BRA", "idade": 28, "pe_dominante": "Direito", "altura_cm": 185, "posicao": "CT", "clube": "Flamengo", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 23_000_000, "tier": 0.91},
    {"player_id": "yuri_alberto", "nome": "Yuri Alberto", "nacionalidade": "BRA", "idade": 24, "pe_dominante": "Direito", "altura_cm": 182, "posicao": "CT", "clube": "Corinthians", "liga_id": "BRA_1", "fim_contrato": "2027-12-31", "valor_mercado_eur": 16_000_000, "tier": 0.85},
    {"player_id": "adrian_martinez", "nome": "Adrián Martínez", "nacionalidade": "ARG", "idade": 33, "pe_dominante": "Esquerdo", "altura_cm": 180, "posicao": "CT", "clube": "Racing Club", "liga_id": "ARG_1", "fim_contrato": "2026-12-31", "valor_mercado_eur": 4_000_000, "tier": 0.87},
    {"player_id": "viktor_gyokeres", "nome": "Viktor Gyökeres", "nacionalidade": "SWE", "idade": 27, "pe_dominante": "Direito", "altura_cm": 189, "posicao": "CT", "clube": "Sporting CP", "liga_id": "POR_1", "fim_contrato": "2028-06-30", "valor_mercado_eur": 75_000_000, "tier": 0.95},
    {"player_id": "erling_haaland", "nome": "Erling Haaland", "nacionalidade": "NOR", "idade": 25, "pe_dominante": "Esquerdo", "altura_cm": 195, "posicao": "CT", "clube": "Manchester City", "liga_id": "ENG_1", "fim_contrato": "2034-06-30", "valor_mercado_eur": 200_000_000, "tier": 0.97},
    {"player_id": "lautaro_martinez", "nome": "Lautaro Martínez", "nacionalidade": "ARG", "idade": 28, "pe_dominante": "Direito", "altura_cm": 174, "posicao": "CT", "clube": "Inter de Milão", "liga_id": "ITA_1", "fim_contrato": "2029-06-30", "valor_mercado_eur": 100_000_000, "tier": 0.92},
    {"player_id": "caio_dantas_b", "nome": "Guilherme Dellatorre", "nacionalidade": "BRA", "idade": 33, "pe_dominante": "Direito", "altura_cm": 182, "posicao": "CT", "clube": "Coritiba", "liga_id": "BRA_2", "fim_contrato": "2026-12-31", "valor_mercado_eur": 900_000, "tier": 0.81},
]


def _generate_season_stats(player: dict[str, Any], temporada: str, rng: np.random.Generator) -> dict[str, Any]:
    pos = player["posicao"]
    tier = player["tier"]
    season_year = int(temporada)
    season_delta = 0.0 if season_year == 2026 else float(rng.uniform(-0.06, 0.04))
    q = float(np.clip(tier + season_delta, 0.45, 0.99))

    jogos = int(rng.integers(22, 36))
    jogos_titular = int(np.clip(jogos - int(rng.integers(0, 5)), 10, jogos))
    min_jogo = round(float(rng.uniform(72.0, 90.0)) if pos == "GL" else float(rng.uniform(62.0, 88.0)), 1)
    min_totais = int(round(jogos * min_jogo))

    # Tracking físico: disponível em ligas europeias de topo (ex.: GER_1/ENG_1) e N/A nas demais para demonstrar comportamento real
    has_tracking = player["liga_id"] in ("GER_1", "ENG_1")
    dist_90 = round(float(rng.uniform(9.4, 11.8)) if pos != "GL" else float(rng.uniform(4.2, 5.4)), 2) if has_tracking else None
    sprints_90 = round(float(rng.uniform(14.0, 28.0)) if pos != "GL" else float(rng.uniform(1.0, 3.0)), 1) if has_tracking else None
    vel_max = round(float(rng.uniform(31.0, 35.8)) if pos != "GL" else float(rng.uniform(25.0, 28.5)), 1) if has_tracking else None

    # Ataque por perfil posicional
    attack_mult = {"GL": 0.0, "ZG": 0.12, "LT": 0.18, "VOL": 0.22, "MEI": 0.55, "PT": 0.72, "CT": 1.0}[pos]
    gols = int(round(attack_mult * q * jogos * float(rng.uniform(0.45, 0.72))))
    xg = round(max(0.0, gols * float(rng.uniform(0.82, 1.18)) + float(rng.uniform(0.0, 0.8) * attack_mult)), 2)
    freq_gols = round(min_totais / gols, 1) if gols > 0 else None
    gols_jogo = round(gols / jogos, 2)
    finalizacoes = int(round((gols * float(rng.uniform(5.0, 8.5)) + jogos * 0.7 * attack_mult))) if pos != "GL" else 0
    chutes_certos_jogo = round((finalizacoes * float(rng.uniform(0.32, 0.48))) / jogos, 2) if finalizacoes else 0.0
    grandes_chances_perdidas = int(round(max(0, (xg - gols * 0.5) * float(rng.uniform(0.5, 1.2))))) if pos != "GL" else 0
    conversao_gols_pct = round((gols / finalizacoes) * 100.0, 1) if finalizacoes > 0 else 0.0

    gols_falta = int(rng.integers(0, 3)) if pos in ("MEI", "PT") and gols >= 4 else 0
    eficacia_falta = round(float(rng.uniform(8.0, 22.0)), 1) if gols_falta > 0 else 0.0
    gols_cabeca = int(round(gols * (0.35 if pos == "CT" else 0.55 if pos == "ZG" else 0.12)))
    gols_dentro = max(0, gols - int(round(gols * (0.25 if pos in ("MEI", "PT") else 0.10))))
    gols_fora = max(0, gols - gols_dentro)
    rest_foot = max(0, gols - gols_cabeca)
    if player["pe_dominante"] == "Esquerdo":
        gols_esq = int(round(rest_foot * 0.75))
        gols_dir = rest_foot - gols_esq
    else:
        gols_dir = int(round(rest_foot * 0.75))
        gols_esq = rest_foot - gols_dir
    penaltis_sofridos = int(rng.integers(0, 4)) if pos in ("CT", "PT", "MEI") else 0

    # Passe
    pass_mult = {"GL": 0.05, "ZG": 0.20, "LT": 0.68, "VOL": 0.55, "MEI": 1.0, "PT": 0.82, "CT": 0.42}[pos]
    assistencias = int(round(pass_mult * q * jogos * float(rng.uniform(0.18, 0.36))))
    xa = round(max(0.0, assistencias * float(rng.uniform(0.8, 1.25)) + pass_mult * 1.2), 2)
    acoes_bola = round(float(rng.uniform(30.0, 46.0)) if pos in ("GL", "CT") else float(rng.uniform(48.0, 82.0)) * (0.85 + 0.25 * q), 1)
    grandes_chances_criadas = int(round(pass_mult * q * jogos * float(rng.uniform(0.25, 0.55))))
    passes_decisivos = round(pass_mult * q * float(rng.uniform(1.6, 3.2)), 2)
    passes_certos_pct = round(float(np.clip(72.0 + q * 18.0 + rng.uniform(-3.0, 3.0), 62.0, 94.0)), 1)
    passes_proprio_campo_pct = round(float(np.clip(passes_certos_pct + rng.uniform(3.0, 8.0), 70.0, 97.0)), 1)
    passes_terco_final_pct = round(float(np.clip(passes_certos_pct - rng.uniform(5.0, 14.0), 52.0, 89.0)), 1)
    bolas_longas_pct = round(float(np.clip(48.0 + q * 32.0 + rng.uniform(-5.0, 5.0), 38.0, 86.0)), 1)
    passes_tensos = round(pass_mult * q * float(rng.uniform(2.5, 6.5)), 2)
    cruzamentos_pct = round(float(np.clip(18.0 + q * 24.0 + rng.uniform(-4.0, 4.0), 12.0, 48.0)), 1)

    # Defesa
    def_mult = {"GL": 0.1, "ZG": 1.0, "LT": 0.85, "VOL": 0.95, "MEI": 0.42, "PT": 0.32, "CT": 0.22}[pos]
    clean_sheets = int(round(jogos * float(np.clip(0.20 + q * 0.28 + rng.uniform(-0.06, 0.06), 0.12, 0.58))))
    interceptacoes = round(def_mult * q * float(rng.uniform(1.1, 2.4)), 2)
    desarmes_jogo = round(def_mult * q * float(rng.uniform(1.6, 3.6)), 2)
    rec_ataque = round((0.8 if pos in ("PT", "MEI", "CT") else 0.4) * q * float(rng.uniform(0.5, 1.4)), 2)
    rec_jogo = round((0.45 + 0.55 * def_mult) * q * float(rng.uniform(3.8, 7.8)), 2)
    driblado_jogo = round(float(np.clip((1.15 - q * 0.7) * (0.4 + 0.6 * def_mult) * rng.uniform(0.7, 1.3), 0.1, 1.8)), 2)
    cortes_jogo = round(def_mult * q * float(rng.uniform(2.0, 5.2)) if pos in ("ZG", "LT", "VOL") else float(rng.uniform(0.2, 1.0)), 2)
    bloqueios_jogo = round(def_mult * q * float(rng.uniform(0.4, 1.3)), 2)
    erros_fin = int(rng.integers(0, 3))
    erros_gol = int(rng.integers(0, 2)) if q < 0.85 else 0
    penaltis_cometidos = int(rng.integers(0, 2)) if pos in ("ZG", "LT", "VOL", "GL") else 0
    defesas_pct = round(float(np.clip(64.0 + q * 18.0 + rng.uniform(-2.5, 2.5), 62.0, 86.0)), 1) if pos == "GL" else None
    gols_sofridos = int(round(jogos * float(np.clip(1.45 - q * 0.75 + rng.uniform(-0.1, 0.1), 0.55, 1.55)))) if pos == "GL" else None

    # Outros
    dribles_jogo = round((1.0 if pos in ("PT", "MEI") else 0.55 if pos == "LT" else 0.35 if pos in ("CT", "VOL") else 0.15) * q * float(rng.uniform(1.5, 3.5)), 2)
    duelos_chao_pct = round(float(np.clip(42.0 + q * 24.0 + rng.uniform(-4.0, 4.0), 38.0, 74.0)), 1)
    duelos_aereos_pct = round(float(np.clip((48.0 if pos in ("ZG", "CT", "GL") else 36.0) + q * 26.0 + rng.uniform(-5.0, 5.0), 30.0, 80.0)), 1)
    disputas_pct = round((duelos_chao_pct * 0.65 + duelos_aereos_pct * 0.35), 1)
    perda_posse = round(float(rng.uniform(6.5, 15.5)) if pos != "GL" else float(rng.uniform(4.0, 7.5)), 1)
    faltas_jogo = round(float(rng.uniform(0.6, 1.9)) if pos != "GL" else 0.05, 2)
    faltas_sofridas = round((1.0 if pos in ("PT", "MEI", "CT") else 0.5) * float(rng.uniform(1.0, 2.6)), 2)
    impedimentos = round(float(rng.uniform(0.3, 1.1)) if pos in ("CT", "PT") else float(rng.uniform(0.0, 0.2)), 2)

    # Cartões
    amarelos = int(rng.integers(1, 9)) if pos != "GL" else int(rng.integers(0, 3))
    verm_2am = int(rng.integers(0, 2)) if amarelos >= 6 else 0
    verm = int(rng.integers(0, 2)) if pos in ("ZG", "VOL") and q < 0.76 else 0

    return {
        "player_id": player["player_id"],
        "temporada": temporada,
        "liga_id": player["liga_id"],
        "source": "seed",
        # 1. DADOS
        "nome": player["nome"],
        "nacionalidade": player["nacionalidade"],
        "idade": max(16, player["idade"] - (2026 - season_year)),
        "pe_dominante": player["pe_dominante"],
        "altura_cm": player["altura_cm"],
        "posicao": pos,
        "clube": player["clube"],
        "fim_contrato": player["fim_contrato"],
        "valor_mercado_eur": player["valor_mercado_eur"],
        # 2. PARTIDAS
        "jogos": jogos,
        "jogos_titular": jogos_titular,
        "minutos_por_jogo": min_jogo,
        "minutos_totais": min_totais,
        # 3. CORRIDA
        "distancia_percorrida_90": dist_90,
        "sprints_90": sprints_90,
        "velocidade_maxima_kmh": vel_max,
        # 4. ATACANDO
        "gols": gols,
        "xg": xg,
        "frequencia_gols_min": freq_gols,
        "gols_por_jogo": gols_jogo,
        "finalizacoes": finalizacoes,
        "chutes_certos_por_jogo": chutes_certos_jogo,
        "grandes_chances_perdidas": grandes_chances_perdidas,
        "conversao_gols_pct": conversao_gols_pct,
        "gols_falta": gols_falta,
        "eficacia_gols_falta_pct": eficacia_falta,
        "gols_dentro_area": gols_dentro,
        "gols_fora_area": gols_fora,
        "gols_cabeca": gols_cabeca,
        "gols_perna_esquerda": gols_esq,
        "gols_perna_direita": gols_dir,
        "penaltis_sofridos": penaltis_sofridos,
        # 5. PASSE
        "assistencias": assistencias,
        "xa": xa,
        "acoes_com_bola": acoes_bola,
        "grandes_chances_criadas": grandes_chances_criadas,
        "passes_decisivos": passes_decisivos,
        "passes_certos_pct": passes_certos_pct,
        "passes_proprio_campo_pct": passes_proprio_campo_pct,
        "passes_terco_final_pct": passes_terco_final_pct,
        "bolas_longas_certas_pct": bolas_longas_pct,
        "passes_tensos_certos": passes_tensos,
        "cruzamentos_certos_pct": cruzamentos_pct,
        # 6. DEFENDENDO
        "jogos_sem_sofrer_gols": clean_sheets,
        "interceptacoes": interceptacoes,
        "desarmes_por_jogo": desarmes_jogo,
        "bolas_recuperadas_ataque": rec_ataque,
        "bolas_recuperadas_por_jogo": rec_jogo,
        "driblado_por_jogo": driblado_jogo,
        "cortes_por_jogo": cortes_jogo,
        "chutes_bloqueados_por_jogo": bloqueios_jogo,
        "erros_finalizacao": erros_fin,
        "erros_gol": erros_gol,
        "penaltis_cometidos": penaltis_cometidos,
        "defesas_pct": defesas_pct,
        "gols_sofridos": gols_sofridos,
        # 7. OUTROS
        "dribles_certos_jogo": dribles_jogo,
        "disputas_vencidas_pct": disputas_pct,
        "duelos_chao_ganhos_pct": duelos_chao_pct,
        "duelos_aereos_ganhos_pct": duelos_aereos_pct,
        "perda_posse_jogo": perda_posse,
        "faltas_por_jogo": faltas_jogo,
        "faltas_sofridas_jogo": faltas_sofridas,
        "impedimentos_jogo": impedimentos,
        # 8. CARTÕES
        "cartoes_amarelos": amarelos,
        "cartoes_vermelhos_2am": verm_2am,
        "cartoes_vermelhos": verm,
    }


def seed_initial_players(db: Database, seasons: tuple[str, ...] = ("2024", "2025", "2026")) -> int:
    """Popula o banco local com jogadores iniciais em 3 temporadas (2024, 2025, 2026)."""
    rng = np.random.default_rng(seed=1898)  # Ano de fundação do CR Vasco da Gama
    records: list[dict[str, Any]] = []
    for temporada in seasons:
        for player in SEED_PLAYERS:
            records.append(_generate_season_stats(player, temporada, rng))
    return db.upsert_player_seasons(records)

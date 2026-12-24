import beat

BEATS = [i * 0.5 for i in range(40)]                 # 120 BPM
ONSETS = [[b, 0.5] for b in BEATS] + [[3.25, 1.0], [7.75, 0.9]]


def test_coupes_sur_les_coups_et_dans_les_ecarts():
    cuts = beat.plan_coupes(ONSETS, BEATS, 1.0, 10.0, mini=0.42, maxi=1.4)
    assert cuts[0] == 1.0
    on = {o for o, _ in ONSETS}
    assert all(c in on for c in cuts[1:])
    gaps = [b - a for a, b in zip(cuts, cuts[1:])]
    assert all(0.42 <= g <= 1.4 for g in gaps)
    assert 3.25 in cuts and 7.75 in cuts             # les coups forts sont pris


def test_coupes_sans_aucun_coup_suit_les_temps():
    cuts = beat.plan_coupes([], BEATS, 0.0, 5.0, mini=0.42, maxi=1.4)
    assert all(c in BEATS for c in cuts)


def test_drop_au_saut_d_energie():
    energie = [[t / 4, 0.01 if t / 4 < 8 else 0.2] for t in range(80)]
    assert abs(beat.trouve_drop(energie) - 8.0) < 0.3


def test_flash_sur_les_plus_forts_jamais_la_premiere():
    cuts = [1.0, 3.25, 5.0, 7.75]
    f = beat.forts(ONSETS + [[1.0, 1.0]], cuts, 0.5)
    assert 1.0 not in f and f == {3.25, 7.75}


def test_drop_recale_sur_le_coup_fort():
    onsets = [[12.446, 0.807], [12.725, 0.882], [13.351, 0.299]]
    assert beat.cale_drop(onsets, 13.0) == 12.725
    assert beat.cale_drop([], 13.0) == 13.0


def test_volume_sous_la_phrase():
    calme_puis_fort = [[t / 4, 0.02 if t / 4 < 10 else 0.2] for t in range(80)]
    assert beat.volume_intro(calme_puis_fort, 10.0, 2.0) == 1.0          # montée déjà douce : à fond
    deja_fort = [[t / 4, 0.2] for t in range(80)]
    assert beat.volume_intro(deja_fort, 10.0, 2.0) == 0.35               # même niveau : baissée


def test_niveaux_explose_sans_jamais_pousser_la_musique():
    g_voix, g_avant, g_apres = beat.niveaux(voix=0.1, avant=0.02, apres=0.1)
    assert g_apres == 1.0 and g_avant <= 1.0                  # la musique n'est jamais montée (saturation)
    assert 0.1 * g_apres > 1.4 * 0.1 * g_voix                 # après le drop : plus fort que sa voix, sans excès
    assert 0.02 * g_avant < 0.5 * 0.1 * g_voix                # sous la phrase : nettement sous sa voix


def test_niveaux_voix_tres_basse_la_musique_descend():
    g_voix, g_avant, g_apres = beat.niveaux(voix=0.01, avant=0.1, apres=0.3)
    assert g_voix == 3.0
    assert abs(0.3 * g_apres - 1.6 * 0.01 * g_voix) < 1e-3     # toujours 1,6× sa voix après le drop

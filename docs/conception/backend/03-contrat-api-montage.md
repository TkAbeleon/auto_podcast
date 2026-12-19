# Contrat API — Analyse, montage et diffusion (v1)

Contrat implémenté et testé (voir `backend/tests/test_montage_flow_api.py`). Ce contrat complète [02-contrat-api-episodes.md](02-contrat-api-episodes.md) : il couvre l'analyse des médias, la génération du montage (timeline + rendu), la consultation de la timeline et la diffusion audio.

## Analyse des médias

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| POST | `/api/v1/episodes/{id}/analysis` | 202, tâche | 400 `no_media`, 404, 409 `task_already_running` |
| GET | `/api/v1/episodes/{id}/analysis` | 200, rapport | 404 |

L'analyse ouvre chaque média avec SoundFile et mesure réellement : `sample_rate`, `channels`, `duration_ms`, `peak_dbfs`, `rms_dbfs`, format réel. Un fichier signé correctement mais indécodable est rapporté `error: "audio_unreadable"` sans faire échouer le reste du rapport. Si tous les médias sont lisibles, l'épisode passe à `ready_to_check`, sinon à `failed`.

Rapport : `{episode_id, analyzed_at, items[{media_id, role, original_filename, format, size_bytes, order_index, sample_rate, channels, duration_ms, peak_dbfs, rms_dbfs, audio_format, error, message}], all_readable}`.

## Génération du montage

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| POST | `/api/v1/episodes/{id}/montage` | 202, tâche | 404, 409 `voice_off_missing` / `task_already_running` |
| GET | `/api/v1/episodes/{id}/montage` | 200, état | 404 |

Le traitement exécute, dans l'ordre : segmentation de la voix off si la piste nettoyée est absente ou incohérente avec les bornes persistées ; rééchantillonnage déterministe des sources à la fréquence du projet (copies dans `work/audio`, sources intactes) ; planification de la timeline du profil 01 ; validation des contraintes ; rendu du mélange par blocs si aucun conflit bloquant.

Résultat de la tâche :
- conflit : `{rendered: false, status: "conflict_detected", validation[...], message}` ;
- rendu : `{rendered: true, status: "completed", validation[...], total_duration_ms, output: {filename, size_bytes, duration_ms, sample_rate, channels, peak_dbfs}, segments}`.

Les mesures du rendu sont persistées dans `output/montage.json` : `GET /montage` les lit sans redécoder l'audio (`{episode_status, has_timeline, has_render, render}`).

États de l'épisode après montage : `completed` (rendu), `conflict_detected` (contraintes bloquantes), `failed` (erreur de traitement). Aucune règle absolue n'est jamais violée : en conflit, aucun rendu n'est produit.

Les réglages adaptatifs du ducking sont exposés par `GET/PUT /api/v1/episodes/{id}/settings` : `voice_background_margin_db` (marge RMS cible, défaut 20 dB), `song_duck_min_attenuation_db` (atténuation minimale, défaut −1 dB), `song_duck_attenuation_db` (secours si mesure indisponible, défaut −24 dB), `duck_attack_s` et `duck_release_s`.

## Timeline

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/episodes/{id}/timeline` | 200, plan | 404 `timeline_not_found` |

Réponse : `{profile_id, segments[...], checks[...], removed_markers_ms, total_duration_ms, has_blocking_conflicts}`.

Segment : `{kind (jingle_in|jingle_out|voice|song|bed), start_ms, end_ms, duration_ms, label, media_id, source_start_ms, source_end_ms, gain_db, duck_gain_db, duck_intervals_ms, duck_gain_intervals_db, protected}`.
- Les segments `voice` portent leurs positions dans la piste nettoyée (source compactée, marqueurs retirés).
- Les segments `song` portent les intervalles de ducking (`duck_intervals_ms`) et les triplets `[début_ms, fin_ms, gain_db]` dans `duck_gain_intervals_db` : le gain peut donc varier selon le niveau RMS de chaque voix qui chevauche le chant.
- Les segments `jingle_*` sont marqués `protected: true`.
- `removed_markers_ms` conserve les repères des silences-marqueurs retirés : information de diagnostic uniquement, jamais diffusée.

Contrôle (`checks`) : `{check_id, label, state (pass|warning|blocked), detail}`. Contrôles géométriques : `voice_order`, `voice_gap_30s`, `song_starts_after_voice_start`, `voice_ends_before_song_end`, `song_solo_30s`, `song_ends_before_next_voice_end`, `no_song_overlap`, `bed_margins`, `song_entry_delay`, `bed_no_overlap`, `bed_song_exclusivity`, `bed_duplication`, ainsi que `voice_source_integrity`, `jingles_integrity` et `bed_coverage`. Contrôles de contexte : `jingle_in_present`, `jingle_out_present`, `voice_source_present`, `bed_present`, `song_count`, `song_min_duration`, `duration_target` (avertissement hors de la plage 1 h 25–1 h 35), `bed_coverage` (avertissement si le fond dédié est plus court que sa couverture planifiée).

## Diffusion audio

| Méthode | Chemin | Succès | Erreurs |
|---|---|---|---|
| GET | `/api/v1/episodes/{id}/audio/montage` | 200 (ou 206 avec `Range`) | 404 `artifact_not_found` |
| GET | `/api/v1/episodes/{id}/audio/voice-off-clean` | 200 (ou 206) | 404 |
| GET | `/api/v1/episodes/{id}/audio/media/{media_id}` | 200 (ou 206) | 404 `media_not_found` / `artifact_not_found` |

- Support de l'en-tête `Range` (HTTP 206, `Content-Range`) : la recherche temporelle du lecteur audio du navigateur fonctionne sur les gros fichiers. Un `Range` invalide renvoie 416 avec `Content-Range: bytes */<taille>`.
- `Content-Disposition: inline` : l'attribut `download` du navigateur suffit pour l'export.
- Aucun chemin interne n'est exposé ; les artefacts sont servis depuis les dossiers dédiés de l'épisode.

## Décisions transverses

- **Tasks** : un seul travailleur en mémoire (sans queue externe). L'état des tâches est perdu au redémarrage ; les artefacts persistés (bornes, timeline, rendu) restent consultables. Pas d'annulation en v1.
- **Progression réelle** : le mixage signale chaque bloc traité (progression continue) ; l'analyse signale chaque média ; la segmentation reste grossière (le DSP n'émet pas d'étape intermédiaire). Aucun pourcentage inventé.
- **Rééchantillonnage** : polyphase SciPy par blocs avec recouvrement, résultat identique au traitement monobloc. Les sources ne sont jamais modifiées.
- **Ducking adaptatif voix prioritaire** : le RMS de chaque intervention vocale, de chaque chant et du fond dédié est mesuré ; chaque fond est visé environ 20 dB sous la voix. La réduction est plafonnée à 30 dB (gain conservé entre −30 et −1 dB) afin que le fond ne soit pas coupé totalement. Les chants utilisent `song_duck_attenuation_db` comme gain de secours (défaut −24 dB) et le fond dédié `bed_attenuation_db` (défaut −24 dB). Les attaques/relâchements des chants (défauts 0,8 s / 2,2 s) utilisent une courbe smoothstep ; le fond dédié change progressivement entre segments grâce à ses fondus smoothstep d'environ 180 ms.
- **Fond dédié trop court** : il est dupliqué (portions consécutives bord à bord, vitesse normale, sans superposition ni silence ajouté) ; `bed_coverage` et `bed_duplication` rapportent la couverture. Un fond de moins d'une seconde bloque (`bed_present`).
- **Durée cible** : plage 1 h 25 – 1 h 35, idéal 1 h 30 (`target_duration_ideal_s`). Le contrôle `duration_target` indique les durées légales minimale et maximale ; cible impossible ou sources insuffisantes = avertissement, jamais de règle assouplie.
- Le seuil de silence, les niveaux de ducking et les marges effectives restent des conventions documentées dans le profil 01, modifiables par épisode via les réglages de montage.

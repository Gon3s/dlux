---
name: api-smoke
description: Vérifie que les endpoints de l'API backend DLux répondent, via la collection Bruno (dossier bruno/), en lecture seule par défaut. À utiliser après un démarrage du backend, quand un endpoint change, ou quand l'utilisateur demande de "tester l'API / vérifier les endpoints".
---

# api-smoke

Ne jamais lancer la collection contre la production.

| Dossier de `bruno/` | Contenu | Quand |
|---|---|---|
| `read/` | Lectures, sans appel à Wawacity | Par défaut |
| `source/` | Recherche et épisodes, interroge le vrai Wawacity | Si le scraper change. Un 503 peut venir du site. |
| `write/` | Téléchargements, favoris, historique, réglages | Si une route d'écriture change |

## Lancer

Démarrer le backend isolé du skill `verify` (étape 1, la construction du frontend est
inutile ici), puis :

```bash
cd bruno && API_TOKEN=verify npx @usebruno/cli run read -r --env isolated
```

Remplacer `read` par `source` ou `write` selon le tableau. Arrêter le backend à la fin.

- Le jeton vient toujours de la variable `API_TOKEN`. Ne jamais l'écrire dans un `.bru`.
- `--env local` vise un backend de développement sur le port 8000, avec son propre
  `API_TOKEN`. S'en tenir à `read`.
- `write/` refuse chaque requête avant l'envoi si la cible n'est pas
  `http://127.0.0.1:8010` ou si le jeton n'est pas `verify`. Ne pas contourner ce refus.
- `write/` crée un téléchargement factice, qui doit finir en erreur faute de clé debrid.

## Ajouter une requête

`auth: inherit`, dans `read/` si elle ne modifie rien, sinon dans `write/`.

## Critère de succès

Toutes les requêtes du dossier lancé passent. Rapporter toute route en erreur avec son
code HTTP.

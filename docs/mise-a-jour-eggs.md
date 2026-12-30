# Mise à jour des eggs et des images Docker

Ce document explique ce qui se passe quand on corrige un egg (ou son image
Docker) **après** que des utilisateurs ont déjà installé des serveurs à partir
de celui-ci.

## Réponse courte

- Les corrections d'un egg ou de son image Docker **ne s'appliquent pas**
  automatiquement aux serveurs déjà installés.
- Seuls les **nouveaux** serveurs (ou une réinstallation) utilisent la
  dernière version.
- Pour mettre à jour un serveur existant, il faut le **réinstaller**, ce qui
  **efface ses données**.

## Pourquoi il y a deux couches

Un egg Pterodactyl comporte deux éléments versionnés séparément :

1. **L'egg lui-même** : commande de démarrage, script d'installation,
   variables, fichiers de configuration.
2. **L'image Docker** référencée par l'egg (ici
   `registry.axel-l.fr/neoheberg_egg/nodejs:<tag>`).

Ces deux éléments ont le même comportement : ils sont **figés** au moment de
l'installation du serveur.

## Ce qui se passe concrètement

### 1. L'egg

Quand un utilisateur installe un serveur, Pterodactyl **copie** toute la
définition de l'egg dans le serveur. Chaque serveur garde ensuite **sa propre
copie**, indépendante de l'egg d'origine.

→ Modifier l'egg ensuite ne change rien aux serveurs existants.

### 2. L'image Docker

L'egg référence un tag (par ex. `:latest`). Au moment de l'installation, la
machine Wings **tire** cette image et la garde en cache local.

→ Pousser un nouveau `:latest` sur Harbor ne force pas la mise à jour des
serveurs existants : ils continuent d'utiliser l'image déjà téléchargée.

## Récapitulatif par situation

- **Correction de l'egg** : les nouveaux serveurs reçoivent la version
  corrigée ; les serveurs existants gardent l'ancienne version.
- **Nouvelle image Docker (`:latest`)** : les nouveaux serveurs tirent la
  nouvelle image ; les serveurs existants gardent l'ancienne image en cache.
- **Correctif critique de sécurité** : les nouveaux serveurs sont protégés ;
  les serveurs existants doivent être réinstallés manuellement.

## Exception : cloudflared (egg LibreTranslate)

Le binaire `cloudflared` de l'egg LibreTranslate n'est **pas** figé : il est
stocké dans le volume du serveur (`.neoheberg/bin/cloudflared`) et se met à
jour tout seul (au démarrage puis toutes les N heures), après vérification de
son empreinte SHA-256. Aucune réinstallation n'est nécessaire pour suivre les
nouvelles versions de cloudflared.

## Comment mettre à jour un serveur existant

1. **Réinstaller le serveur** (bouton « Réinstaller » du panel) :
   - re-tire l'image et re-exécute le setup ;
   - ⚠️ **efface toutes les données** du serveur (le volume est remis à zéro).
2. **Purge manuelle de l'image sur l'hôte Wings** (uniquement pour un
   correctif qui ne touche que l'image runtime, pas le script) : le prochain
   démarrage re-tire `:latest`. C'est une opération d'administration, à faire
   avec précaution.

## Bonnes pratiques

- **Tester avant de publier** : il n'y a pas de filet de sécurité après coup.
- **Garder la rétrocompatibilité** : un nouveau script / une nouvelle image ne
  doit pas casser les serveurs qui ne sont pas encore mis à jour.
- **Tagger par sha** : chaque build pousse `:latest` + `:<sha>` pour pouvoir
  revenir en arrière.
- **Rétention Harbor** : purger les anciens tags pour ne pas remplir le quota.

## Publier une nouvelle version d'un egg

Chaque egg a un numéro dans [versions.json](../versions.json). Le panel
d'administration le lit pour signaler les applications NeoDactyl en retard.

1. Modifier l'egg, ou un de ses fichiers dans `docker/`.
2. Noter le nouveau numéro et les nouvelles empreintes :

   ```bash
   python3 tools/versions.py --bump neodactyl-nodejs 1.0.1
   ```

   - `1.0.1` : correction sans effet sur le client.
   - `1.1.0` : ajout, par exemple une version du langage.
   - `2.0.0` : changement qui peut casser une application existante.
3. Contrôler : `python3 tools/versions.py --check`. La CI refuse un egg changé
   sans nouveau numéro.
4. **Eggs NeoDactyl seulement** : dans le dépôt du dashboard, lancer
   `php tools/eggs_pull.php`, puis committer et déployer. La boutique vend sa
   propre copie de l'egg : sans cette étape, elle garde l'ancienne version.

Nouvel egg : ajouter son entrée dans `versions.json` avec des empreintes vides
(`""`), puis lancer `--bump`.

# Tactique Tacheté — Solveur de combat tactique Dofus

Solveur pour le dernier combat tactique de la quête **« En ce jardin qui nous unit »** permettant d'obtenir le **Dofus Tacheté** dans le MMORPG [Dofus](https://www.dofus.com).

Ce combat est un puzzle : 20 Souffles (10 noirs **Wukin**, 10 blancs **Wukang**) sont placés aléatoirement sur la carte. L'objectif est de les rendre **tous de la même couleur** en utilisant les sorts à disposition. Les positions changent à chaque tentative, un guide statique ne suffit donc pas — cet outil calcule automatiquement la solution optimale.

## Fonctionnalités

- Grille isométrique interactive reproduisant fidèlement la carte du combat
- Placement libre des souffles noirs/blancs et du joueur
- Résolution automatique par algorithme de recherche (beam search avec restarts aléatoires)
- Replay pas-à-pas de la solution avec mise en surbrillance des cibles et cascades
- Caméra avec zoom et déplacement

## Installation

### 1. Installer Python

Si Python n'est pas déjà installé sur votre machine :

- **Windows** : Ouvrez le **Microsoft Store**, recherchez « Python » et installez la dernière version (3.12 ou plus récent). Vous pouvez aussi le télécharger depuis [python.org](https://www.python.org/downloads/).
- **Mac** : Ouvrez un terminal et tapez `brew install python3` (nécessite [Homebrew](https://brew.sh)), ou téléchargez depuis [python.org](https://www.python.org/downloads/).

Pour vérifier que Python est bien installé, ouvrez un terminal (ou PowerShell sous Windows) et tapez :

```
python --version
```

Vous devriez voir quelque chose comme `Python 3.12.x`.

### 2. Télécharger le projet

Téléchargez le dossier du projet et placez-le où vous voulez sur votre ordinateur.

### 3. Installer les dépendances

Ouvrez un terminal dans le dossier du projet, puis lancez :

```
pip install -r requirements.txt
```

Cela installe **pygame-ce**, la seule dépendance nécessaire.

### 4. Lancer l'application

Toujours dans le même dossier :

```
python main.py
```

## Guide d'utilisation

### Phase 1 — Placement des entités

Au lancement, vous êtes en mode **placement**. Reproduisez les positions du combat sur la grille :

| Action | Contrôle |
|--------|----------|
| Placer un souffle (noir → blanc → vide) | **Clic gauche** sur une case |
| Placer le joueur | **Clic droit** sur une case |
| Tout effacer | Touche **C** ou bouton **Effacer** |
| Zoomer / Dézoomer | **Molette** de la souris |
| Déplacer la caméra | **Clic molette** (bouton du milieu) + glisser |

Le panneau en haut à gauche affiche le nombre de souffles noirs et blancs placés.

### Phase 2 — Résolution

Une fois les 20 souffles et le joueur placés, appuyez sur **Entrée** ou cliquez sur **Résoudre**.

Le solveur cherche une solution. L'écran affiche :
- Le nombre d'états explorés
- Le meilleur score trouvé (nombre de souffles minoritaires restants)
- La tentative en cours (jusqu'à 5 tentatives avec stratégies différentes)
- Le temps écoulé

Vous pouvez annuler à tout moment avec **Échap**.

### Phase 3 — Replay de la solution

Si une solution est trouvée, le mode **replay** s'affiche :

| Action | Contrôle |
|--------|----------|
| Étape suivante | **Flèche droite** ou bouton **Next >>** |
| Étape précédente | **Flèche gauche** ou bouton **<< Prev** |
| Lecture automatique | **Espace** ou bouton **Play** |
| Aller au début | Touche **Début** (Home) |
| Aller à la fin | Touche **Fin** (End) |
| Retour au placement | **Échap** ou bouton **Retour** |

Les cases ciblées sont mises en surbrillance jaune, et les souffles affectés par cascade en orange.

## Mécanique des sorts

### Vibration Paradoxale (VP)

- **Coût** : 1 PA, 1 PV
- **Portée** : en ligne, nécessite une ligne de vue
- **Effet** : Inverse la couleur de la cible. Si elle était noire → poussée d'une case ; si blanche → attirée d'une case. Puis **cascade** : tous les souffles partageant la même ligne ou colonne que la case d'arrivée sont inversés.

### Réciprocité

- **Coût** : 2 PA, 3 PV
- **Portée** : 2 à 5 cases, pas besoin de ligne de vue
- **Effet** : Inverse la couleur de la cible, échange les positions joueur ↔ cible, puis **cascade** depuis l'ancienne position du joueur.

### Ligne de vue

Les **obstacles** et les **souffles** (entités) bloquent la ligne de vue. Un souffle ciblé ne se bloque pas lui-même.

## Dépannage

- **« Pas de solution trouvée »** : Vérifiez que les positions correspondent exactement au combat. Le solveur peut parfois échouer sur des configurations très complexes — relancez la résolution.
- **L'application ne se lance pas** : Vérifiez que Python et pygame-ce sont bien installés (`pip install -r requirements.txt`).
- **La grille est trop petite/grande** : Utilisez la molette pour zoomer, et le clic du milieu pour déplacer la vue.

# KeyRemap

Application Windows autonome pour remapper le clavier avec une interface graphique. Elle utilise Python et tkinter, sans dépendance externe.

Exemple : choisir `F10` comme touche initiale et `é` comme touche finale envoie directement le caractère `é`.

## Lancer l’application

1. Installer Python 3 avec l’option **tkinter**.
2. Télécharger `keyremap.py` depuis ce dépôt.
3. Ouvrir un terminal dans le dossier du fichier et lancer :

```bat
python keyremap.py
```

La fenêtre KeyRemap s’ouvre. Sans autre argument, la correspondance `F10 → é` est présente.

## Choisir les touches

1. Dans **Touche initiale**, choisis ou saisis la touche à remapper, par exemple `F10`.
2. Dans **Touches finales**, saisis `é`, `2`, `U+00E9` ou une séquence comme `é, ENTER`.
3. Règle la **latence entre chaque touche** en millisecondes. Elle est appliquée entre les touches d’une séquence ; `0` désactive le délai.
4. Clique sur **Ajouter la correspondance**.
5. Répète pour ajouter plusieurs correspondances.
6. Clique sur **Démarrer**. Le statut doit indiquer `Remappage actif.`
7. Clique sur **Arrêter** pour désactiver le remappage.

Sélectionne une ligne et clique sur **Supprimer** pour retirer une correspondance.

Les caractères accentués comme `é` sont envoyés directement. Tu peux aussi utiliser leur code Unicode, par exemple `U+00E9`. Sur un clavier AZERTY, `2` produit également `é`.

## Maintenir une touche appuyée

Coche **Maintenir les touches finales appuyées** puis règle la **durée de maintien** en millisecondes :

- `0` : la touche reste appuyée jusqu’à **Arrêter** ou la fermeture de l’application.
- Une valeur supérieure à `0` : la touche est relâchée automatiquement après cette durée.

Toutes les touches encore maintenues sont relâchées à l’arrêt pour éviter une touche coincée.

Exemples en ligne de commande :

```bat
python keyremap.py --map "F10=é" --hold --hold-duration 0
python keyremap.py --map "F10=é" --hold --hold-duration 500
```

## Droits administrateur

Si le remappage ne fonctionne pas dans une application lancée en administrateur, clique sur **Relancer en administrateur** dans la fenêtre et accepte la demande Windows. Les correspondances, la latence et les options de maintien sont conservées lors de la relance.

Tu peux aussi ouvrir le terminal en administrateur avant de lancer :

```bat
python keyremap.py
```

Ou demander directement l’élévation :

```bat
python keyremap.py --elevate
```

## Correspondances et latence au lancement

Envoyer `é` puis `ENTER` avec 100 ms entre les deux :

```bat
python keyremap.py --map "F10=é, ENTER" --latency 100
```

Définir plusieurs correspondances :

```bat
python keyremap.py --map F10=é --map F9=ENTER
```

L’ancien exemple `F10=é(2)` reste accepté et équivaut à `F10=2`.

Créer `mappings.json` :

```json
{
  "F10": "é",
  "F9": "é, ENTER",
  "F8": "SPACE"
}
```

Puis lancer :

```bat
python keyremap.py --config mappings.json --latency 100
```

Les options `--map` s’ajoutent au fichier et remplacent une correspondance du même nom.

## Mode terminal

Pour utiliser le mode terminal sans interface :

```bat
python keyremap.py --cli
```

Appuyer sur `Ctrl+C` pour arrêter.

## Touches prises en charge

- Lettres `A` à `Z` et chiffres `0` à `9`.
- Touches de fonction `F1` à `F24`.
- `ENTER`, `ESC`, `TAB`, `SPACE`, `BACKSPACE`, `DELETE`, `INSERT`.
- `HOME`, `END`, `PAGEUP`, `PAGEDOWN`, `UP`, `DOWN`, `LEFT`, `RIGHT`.
- `LSHIFT`, `RSHIFT`, `LCTRL`, `RCTRL`, `LALT`, `RALT`, `LWIN`, `RWIN`.
- Caractères Unicode comme `é`, ou codes `U+00E9`.
- Les noms commençant par `VK_` sont acceptés, par exemple `VK_F10`.

## Tests

```bat
python -m unittest -v
```

Les tests de configuration fonctionnent sur tous les systèmes. L’interface, les caractères Unicode et le hook clavier doivent être testés sous Windows.

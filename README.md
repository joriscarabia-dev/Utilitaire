# KeyRemap

Application Windows autonome pour remapper le clavier avec une interface graphique. Elle utilise Python et tkinter, sans dépendance externe.

Exemple : sur un clavier AZERTY, choisir `F10` comme touche initiale et `2` comme touche finale produit `é`.

## Lancer l’application

1. Installer Python 3 avec l’option **tkinter**.
2. Télécharger `keyremap.py` depuis ce dépôt.
3. Ouvrir un terminal dans le dossier du fichier et lancer :

```bat
python keyremap.py
```

La fenêtre KeyRemap s’ouvre. Sans autre argument, la correspondance `F10 → 2` est présente.

## Choisir les touches

1. Dans **Touche initiale**, choisis ou saisis la touche à remapper, par exemple `F10`.
2. Dans **Touche finale**, choisis la touche à envoyer, par exemple `2` pour obtenir `é` en AZERTY.
3. Clique sur **Ajouter la correspondance**.
4. Répète pour ajouter plusieurs correspondances.
5. Clique sur **Démarrer**. Le statut doit indiquer `Remappage actif.`
6. Clique sur **Arrêter** pour désactiver le remappage.

Sélectionne une ligne et clique sur **Supprimer** pour retirer une correspondance.

## Droits administrateur

Si le remappage ne fonctionne pas dans une application lancée en administrateur, clique sur **Relancer en administrateur** dans la fenêtre et accepte la demande Windows. Les correspondances sont conservées lors de la relance.

Tu peux aussi ouvrir le terminal en administrateur avant de lancer :

```bat
python keyremap.py
```

Ou demander directement l’élévation :

```bat
python keyremap.py --elevate
```

## Correspondances au lancement

Définir plusieurs correspondances :

```bat
python keyremap.py --map F10=2 --map F9=ENTER
```

L’exemple avec le nom accentué est aussi accepté :

```bat
python keyremap.py --map "F10=é(2)"
```

Créer `mappings.json` :

```json
{
  "F10": "2",
  "F9": "ENTER",
  "F8": "SPACE"
}
```

Puis lancer :

```bat
python keyremap.py --config mappings.json
```

Les options `--map` s’ajoutent au fichier et remplacent une correspondance du même nom.

## Mode terminal

Pour utiliser l’ancien mode terminal sans interface :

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
- Les noms commençant par `VK_` sont acceptés, par exemple `VK_F10`.

## Tests

```bat
python -m unittest -v
```

Les tests de configuration fonctionnent sur tous les systèmes. L’interface et le hook clavier doivent être testés sous Windows.

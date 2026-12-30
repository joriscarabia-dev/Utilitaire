# KeyRemap

Petit remapper de clavier pour Windows, écrit en Python sans dépendance externe. Il permet d'exécuter une touche quand une autre est pressée.

Exemple : sur un clavier AZERTY, `F10` produit `é`, car la touche `2` produit `é`.

## Utilisation

Installer Python 3, puis lancer depuis un terminal Windows :

```bat
python keyremap.py
```

Sans argument, la correspondance `F10 → 2` est active. Maintenir le script ouvert dans le terminal ; appuyer sur `Ctrl+C` pour l'arrêter.

Définir plusieurs correspondances :

```bat
python keyremap.py --map F10=2 --map F9=ENTER
```

L'exemple avec le nom de la touche accentuée est aussi accepté :

```bat
python keyremap.py --map "F10=é(2)"
```

## Fichier de configuration

Créer `mappings.json` :

```json
{
  "F10": "2",
  "F9": "ENTER",
  "F8": "SPACE"
}
```

Lancer :

```bat
python keyremap.py --config mappings.json
```

Les options `--map` s'ajoutent au fichier et remplacent une correspondance du même nom :

```bat
python keyremap.py --config mappings.json --map F10=F9
```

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

Les tests de configuration fonctionnent sur tous les systèmes. Le hook clavier lui-même doit être testé sous Windows.

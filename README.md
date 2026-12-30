# KeyRemap

Application Windows autonome avec deux modes d’envoi : **Texte libre** et **Touches**. Elle utilise Python et tkinter, sans dépendance externe.

## Lancer l’application

1. Installer Python 3 avec l’option **tkinter**.
2. Télécharger `keyremap.py` depuis ce dépôt.
3. Ouvrir un terminal dans le dossier du fichier et lancer :

```bat
python keyremap.py
```

La fenêtre KeyRemap s’ouvre en mode **Texte libre** par défaut.

## Envoyer du texte libre

1. Laisse le mode **Texte libre** sélectionné.
2. Choisis la **touche initiale**, par exemple `F10`.
3. Dans le champ de texte, saisis exactement ce que tu veux envoyer.
4. Règle la **latence entre chaque envoi** en millisecondes si nécessaire.
5. Clique sur **Ajouter la correspondance**, puis sur **Démarrer**.

Tout le texte est recopié : espaces au début et à la fin, accents, ponctuation, virgules et majuscules sont conservés. Les mots qui ne sont pas des touches ne provoquent plus d’erreur.

Exemple en ligne de commande :

```bat
python keyremap.py --map "F10= Bonjour, à tous ! " --latency 50
```

Les guillemets préservent les espaces au début et à la fin du texte.

## Mode Touches

Sélectionne **Touches** pour envoyer de vraies touches :

- `é`, `2` ou `U+00E9` ;
- une séquence comme `é, ENTER` ;
- les touches de la liste : `F1` à `F24`, lettres, chiffres, flèches, etc.

Dans ce mode, les mots inconnus restent signalés comme invalides.

## Maintenir une touche appuyée

Disponible uniquement en mode **Touches**. Coche **Maintenir les touches finales appuyées** puis règle la durée :

- `0` : la touche reste appuyée jusqu’à **Arrêter** ou la fermeture.
- Une valeur supérieure à `0` : la touche est relâchée automatiquement après cette durée.

Les touches encore maintenues sont relâchées à l’arrêt pour éviter une touche coincée.

## Droits administrateur

Si l’envoi ne fonctionne pas dans une application lancée en administrateur, clique sur **Relancer en administrateur** et accepte la demande Windows. Le mode, les correspondances, la latence et les options de maintien sont conservés.

Tu peux aussi demander directement l’élévation :

```bat
python keyremap.py --elevate
```

## Fichier de configuration

En mode texte :

```json
{
  "F10": "é",
  "F9": "Bonjour, à tous !"
}
```

Lancer :

```bat
python keyremap.py --config mappings.json --mode text --latency 50
```

En mode touches, utilise `--mode keys` et des valeurs comme `é`, `2` ou `é, ENTER`.

## Mode terminal

Pour utiliser le mode terminal sans interface :

```bat
python keyremap.py --cli
```

Appuyer sur `Ctrl+C` pour arrêter.

## Tests

```bat
python -m unittest -v
```

Les tests vérifient notamment la conservation exacte du texte arbitraire, les caractères Unicode et les trois comportements de relâchement. L’interface et l’envoi clavier doivent être testés sous Windows.

"""La mise en forme du rapport : les tableaux, les listes et quelques nombres."""

from charts import short


def table(sides, head, rows):
    """Met un tableau en forme. `sides` range chaque colonne à gauche (l, les mots) ou à droite (r, les nombres)."""
    rule = "|".join("---:" if side == "r" else "---" for side in sides)
    lines = [f"| {' | '.join(map(str, cells))} |" for cells in [head, *rows]]
    return "\n".join([lines[0], f"|{rule}|", *lines[1:]])


def bullets(lines):
    return "\n".join(f"- {line}" for line in lines)


def points(count):
    """Écrit un nombre de points de volatilité. En français, le pluriel commence à deux."""
    return f"{short(count)} point{'s' if count >= 2 else ''}"


def join(words):
    """Relie des mots : « a, b et c »."""
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} et {words[-1]}"

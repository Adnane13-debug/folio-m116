"""Dessiner les médianes du CSV en SVG, sans bibliothèque externe."""
import csv
from html import escape
from pathlib import Path


def texte(x, y, contenu, taille=14):
    return f'<text x="{x}" y="{y}" font-size="{taille}">{escape(str(contenu))}</text>'


def dessiner(dossier):
    with (dossier / "resume.csv").open(encoding="utf8", newline="") as f:
        lignes = {(r["opération"], r["moteur"], r["phase"]): float(r["médiane_ms"])
                  for r in csv.DictReader(f)}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="880" viewBox="0 0 960 880" role="img">',
           '<title>Comparaison des médianes, avant et après indexation</title>',
           '<rect width="960" height="880" fill="#f6f8fc"/>',
           '<g font-family="system-ui,sans-serif" fill="#172641">',
           texte(32, 43, f"Folio · Jeu {dossier.name}", 27),
           texte(32, 70, "Médianes en millisecondes, aller-retour Python. Échelle propre à chaque opération.", 15)]
    groupes = [("PostgreSQL", "avant", "#809fc9"), ("PostgreSQL", "après", "#26578c"),
               ("MongoDB", "avant", "#85b4a1"), ("MongoDB", "après", "#1c6656")]
    for i, (op, titre) in enumerate([("insertion", "Insérer 1 000 prêts et confirmer le commit"),
                                     ("recherche", "Chercher un préfixe de titre"),
                                     ("historique", "Consulter l’historique d’un adhérent"),
                                     ("mois", "Compter les prêts par mois")]):
        y = 91 + i * 193
        maximum = max(lignes[op, moteur, phase] for moteur, phase, _ in groupes) or 1
        svg.extend([f'<rect x="22" y="{y}" width="916" height="176" rx="12" fill="#fff"/>',
                    texte(40, y + 28, titre, 18)])
        for j, (moteur, phase, couleur) in enumerate(groupes):
            valeur = lignes[op, moteur, phase]
            largeur = 608 * valeur / maximum
            ligne = y + 45 + j * 27
            svg.extend([
                texte(41, ligne + 14, f"{moteur} · {phase}"),
                f'<rect x="220" y="{ligne}" width="{largeur:.2f}" height="17" rx="3" fill="{couleur}"/>',
                texte(230 + largeur, ligne + 14, f"{valeur:.3f} ms".replace(".", ","), 13),
            ])
    svg.extend(["</g>", "</svg>"])
    (dossier / "comparaison.svg").write_text("\n".join(svg) + "\n", encoding="utf8")


if __name__ == "__main__":
    for jeu in ("synthetique", "reel"):
        dessiner(Path("benchmarks/phase6") / jeu)

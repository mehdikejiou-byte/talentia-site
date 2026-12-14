"""Génère les fiches PDF TALENTIA à partir des mêmes données que le site.

- une fiche PDF par formation : dist/pdf/<code>.pdf
- un export complet daté (preuve pour l'audit Qualiopi) : dist/pdf/talentia-fiches-AAAA-MM-JJ.pdf

Le logo Qualiopi n'apparaît pas sur les fiches : sa charte d'usage interdit
de l'apposer sur un support consacré à une seule formation.
"""
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

ROOT = Path(__file__).parent
VERT, OCRE, ENCRE, TEXTE, GRIS = HexColor("#215E2D"), HexColor("#8A5520"), HexColor("#16231A"), HexColor("#2C3530"), HexColor("#5B665F")
VOILE, FILET = HexColor("#F3F6F2"), HexColor("#E2E6E1")

for nom in ["Lexend-Medium", "Lexend-SemiBold", "Inter-Regular", "Inter-SemiBold", "Inter-Italic"]:
    pdfmetrics.registerFont(TTFont(nom, str(ROOT / "fonts-pdf" / f"{nom}.ttf")))
pdfmetrics.registerFontFamily("Inter", normal="Inter-Regular", bold="Inter-SemiBold", italic="Inter-Italic", boldItalic="Inter-SemiBold")

S = {
    "titre": ParagraphStyle("titre", fontName="Lexend-SemiBold", fontSize=17, leading=21, textColor=ENCRE, spaceAfter=5),
    "accroche": ParagraphStyle("accroche", fontName="Inter-Italic", fontSize=9.5, leading=13.5, textColor=GRIS, spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName="Lexend-Medium", fontSize=11.5, leading=15, textColor=VERT, spaceBefore=9, spaceAfter=3),
    "h3": ParagraphStyle("h3", fontName="Inter-SemiBold", fontSize=9, leading=12, textColor=ENCRE, spaceBefore=5, spaceAfter=1),
    "texte": ParagraphStyle("texte", fontName="Inter-Regular", fontSize=8.7, leading=12.2, textColor=TEXTE),
    "puce": ParagraphStyle("puce", fontName="Inter-Regular", fontSize=8.7, leading=12.2, textColor=TEXTE, leftIndent=10, bulletIndent=1),
    "lib": ParagraphStyle("lib", fontName="Lexend-Medium", fontSize=6.3, leading=8, textColor=GRIS),
    "val": ParagraphStyle("val", fontName="Inter-Regular", fontSize=8.3, leading=11, textColor=ENCRE),
    "valg": ParagraphStyle("valg", fontName="Inter-SemiBold", fontSize=8.3, leading=11, textColor=ENCRE),
    "pied": ParagraphStyle("pied", fontName="Inter-Regular", fontSize=7, leading=9.5, textColor=GRIS),
    "etiquette": ParagraphStyle("etiquette", fontName="Lexend-Medium", fontSize=7, leading=9, textColor=ENCRE),
}
MARGE = 18 * mm
LARGE = A4[0] - 2 * MARGE


# Variante compacte, utilisée quand une fiche déborde de peu sur une 2e page
SC = dict(S)
for _k, _t, _l in [("texte", 8.1, 11), ("puce", 8.1, 11), ("val", 7.8, 10.2), ("valg", 7.8, 10.2), ("pied", 6.6, 8.6), ("accroche", 9, 12.5)]:
    SC[_k] = ParagraphStyle(_k + "c", parent=S[_k], fontSize=_t, leading=_l)
SC["h2"] = ParagraphStyle("h2c", parent=S["h2"], fontSize=11, leading=14, spaceBefore=6, spaceAfter=2)
SC["h3"] = ParagraphStyle("h3c", parent=S["h3"], fontSize=8.5, leading=11, spaceBefore=3, spaceAfter=0)
STYLES = S


def p(texte, style="texte"):
    return Paragraph(escape(str(texte or "")), STYLES[style])


def etiquettes(f):
    a = Paragraph(escape("Socle commun" if f["type"] == "Socle commun" else "Formation spécifique"), ParagraphStyle("e1", parent=S["etiquette"], textColor=white))
    b = Paragraph(escape("Équipes éducatives et soignantes" if f["niveau"] == "Équipes" else "Encadrement et direction"), S["etiquette"])
    t = Table([[a, b]], colWidths=[None, None], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), OCRE), ("BACKGROUND", (1, 0), (1, 0), VOILE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    t._argW = [pdfmetrics.stringWidth(a.text, "Lexend-Medium", 7) + 16, pdfmetrics.stringWidth(b.text, "Lexend-Medium", 7) + 16]
    return t


def tableau_infos(f):
    cases = [("PUBLIC", f["public_vise"], True), ("PRÉREQUIS", f["prerequis"], True), ("DURÉE", f["duree"], True), ("TARIF", f["tarif"], True),
             ("MODALITÉS", f["modalites"], False), ("DÉLAIS D'ACCÈS", f["delais_acces"], False),
             ("FINANCEMENT", f["financement"], False), ("RECONNAISSANCE", f["reconnaissance"], False)]
    cell = lambda c: [p(c[0], "lib"), Spacer(1, 2), p(c[1], "valg" if c[2] else "val")]
    t = Table([[cell(c) for c in cases[:4]], [cell(c) for c in cases[4:]]], colWidths=[LARGE / 4] * 4)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), VOILE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LINEBELOW", (0, 0), (-1, 0), 1, white), ("LINEAFTER", (0, 0), (-2, -1), 1, white),
                           ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def contenu_fiche(f, mois, compact=False):
    global STYLES
    STYLES = SC if compact else S
    h = [etiquettes(f), Spacer(1, 7), p(f["intitule"], "titre"), p(f["accroche"], "accroche"), tableau_infos(f)]
    h += [p("Objectifs pédagogiques", "h2"), p("À l'issue de la formation, les participants seront capables de :")]
    h += [Paragraph(escape(o), STYLES["puce"], bulletText="•") for o in f["objectifs_liste"]]
    h.append(p("Programme", "h2"))
    for b in f["programme_blocs"]:
        bloc = ([p(b["titre"], "h3")] if b["titre"] else []) + [Paragraph(escape(x), STYLES["puce"], bulletText="›") for x in b["points"]]
        h.append(KeepTogether(bloc))
    h += [p("Méthodes pédagogiques", "h2"), p(f["methodes"]), p("Modalités d'évaluation", "h2"), p(f["evaluation"])]
    if f.get("plus_de_2_jours"):
        h += [p("Prévention des violences", "h2"),
              p("Une procédure de signalement des violences, du harcèlement et des discriminations est communiquée aux participants en début de formation.")]
    pied = [Spacer(1, 10),
            Paragraph(f"<b>Conditions tarifaires :</b> {escape(str(f['conditions_tarifaires'] or ''))}", STYLES["pied"]),
            Paragraph(f"<b>Accessibilité :</b> {escape(str(f['accessibilite'] or ''))}", STYLES["pied"]),
            Paragraph(f"Fiche mise à jour en {escape(mois(f['date_maj']))}", STYLES["pied"])]
    h.append(KeepTogether(pied))
    STYLES = S
    return h


class Gabarit(BaseDocTemplate):
    def __init__(self, chemin, site, titre, code_en_tete=True):
        super().__init__(str(chemin), pagesize=A4, leftMargin=MARGE, rightMargin=MARGE, topMargin=30 * mm, bottomMargin=20 * mm,
                         title=titre, author=site["nom"], creator=site["nom"])
        self.site, self.code = site, ""
        cadre = Frame(MARGE, 20 * mm, LARGE, A4[1] - 50 * mm, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        fiche = PageTemplate("fiche", [cadre], onPage=self.decor, onPageEnd=self.code_page)
        couv = PageTemplate("couverture", [Frame(MARGE, 20 * mm, LARGE, A4[1] - 40 * mm, id="c")], onPage=self.decor_couverture)
        self.addPageTemplates([fiche, couv] if code_en_tete else [couv, fiche])

    def afterFlowable(self, fl):
        if getattr(fl, "code_fiche", None):
            self.code = fl.code_fiche

    def decor(self, c, doc):
        c.saveState()
        logo = ROOT / "fonts-pdf" / "logo-pdf.png"
        c.drawImage(str(logo), MARGE, A4[1] - 21 * mm, width=42 * mm, height=42 * mm * 199 / 900, mask="auto")
        c.setStrokeColor(FILET); c.setLineWidth(.6)
        c.line(MARGE, 15 * mm, A4[0] - MARGE, 15 * mm)
        c.setFont("Inter-Regular", 6.8)
        s = self.site
        c.drawString(MARGE, 11 * mm, f"{s['nom']} · {s['adresse']} · SIREN {s['siren']} · NDA {s['nda']} · {s['email']}")
        c.drawRightString(A4[0] - MARGE, 11 * mm, str(doc.page))
        c.restoreState()

    def code_page(self, c, doc):
        c.saveState()
        c.setFont("Lexend-Medium", 9); c.setFillColor(GRIS)
        c.drawRightString(A4[0] - MARGE, A4[1] - 16 * mm, self.code)
        c.restoreState()

    def decor_couverture(self, c, doc):
        c.saveState()
        c.setFillColor(VOILE); c.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        logo = ROOT / "fonts-pdf" / "logo-pdf.png"
        c.drawImage(str(logo), MARGE, A4[1] - 60 * mm, width=90 * mm, height=90 * mm * 199 / 900, mask="auto")
        c.restoreState()


class Marqueur(Spacer):
    """Indique au gabarit le code à afficher en haut de page."""
    def __init__(self, code):
        super().__init__(0, 0)
        self.code_fiche = code


def generer(formations, site, mois, dossier):
    dossier.mkdir(parents=True, exist_ok=True)
    for f in formations:
        chemin = dossier / f"{f['slug']}.pdf"
        f["pdf_compact"] = False
        doc = Gabarit(chemin, site, f"{f['code']} · {f['intitule']}")
        doc.build([Marqueur(f["code"])] + contenu_fiche(f, mois))
        if doc.page > 1:  # déborde : on resserre pour tenir sur une page si possible
            doc2 = Gabarit(chemin, site, f"{f['code']} · {f['intitule']}")
            doc2.build([Marqueur(f["code"])] + contenu_fiche(f, mois, compact=True))
            f["pdf_compact"] = True
            if doc2.page > 1:  # trop long même resserré : on garde la version normale sur 2 pages
                doc = Gabarit(chemin, site, f"{f['code']} · {f['intitule']}")
                doc.build([Marqueur(f["code"])] + contenu_fiche(f, mois))
                f["pdf_compact"] = False

    # Export complet daté
    aujourd_hui = date.today()
    nom = f"talentia-fiches-{aujourd_hui.isoformat()}.pdf"
    doc = Gabarit(dossier / nom, site, f"TALENTIA · Fiches formation publiées au {aujourd_hui.strftime('%d/%m/%Y')}", code_en_tete=False)
    couverture = [Spacer(1, 70 * mm),
                  Paragraph("Fiches formation publiées", ParagraphStyle("c1", parent=S["titre"], fontSize=28, leading=34)),
                  Paragraph(escape(f"État du catalogue au {aujourd_hui.strftime('%d/%m/%Y')} · {len(formations)} formations"),
                            ParagraphStyle("c2", parent=S["accroche"], fontSize=13, leading=18)),
                  Spacer(1, 8),
                  Paragraph("Document généré automatiquement à partir du contenu publié sur le site.", S["texte"]),
                  NextPageTemplate("fiche"), PageBreak()]
    corps = []
    for i, f in enumerate(formations):
        corps += [Marqueur(f["code"])] + contenu_fiche(f, mois, compact=f.get("pdf_compact", False))
        if i < len(formations) - 1:
            corps.append(PageBreak())
    doc.build(couverture + corps)
    return nom

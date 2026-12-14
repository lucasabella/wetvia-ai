# 03. UI/UX-ontwerp

## Ontwerpprincipes

1. **Vertrouwen boven wow.** Het moet aanvoelen als een rustige, betrouwbare overheidsdienst, niet als een glimmende AI-demo. Bij elk antwoord is elke bron met één klik te openen.
2. **Bron eerst.** Elk inhoudelijk punt heeft een klikbaar bronkaartje. Een antwoord zonder bron ziet er visueel anders uit (gestippelde rand + "onzeker").
3. **Tijd zichtbaar.** Elke bron draagt een statusbadge: **Geldend** (groen), **Toekomstig** (blauw, met datum), **Vervallen** (grijs, doorgestreept) of **Wetsvoorstel** (paars). Bovenaan elk antwoord staat "Peildatum: 30-10-2026".
4. **Concept = concept.** Gegenereerde documenten hebben een diagonaal watermerk *CONCEPT* en een gele balk: "Dit is een concept, gemaakt met AI. Laat het controleren voordat u het indient."
5. **Taalniveau B1** in de interface en in de antwoorden. De wettekst zelf blijft letterlijk in het bronpaneel.
6. **Toegankelijk:** WCAG 2.2 AA. Contrast ≥ 4,5:1, alles bedienbaar met het toetsenbord, focus zichtbaar, `prefers-reduced-motion` gerespecteerd en `lang="nl"`.

## Layout (desktop ≥ 1024 px)

```
┌──────────────┬───────────────────────────────────────┬──────────────────────┐
│ § Wetvia     │  Peildatum 30-10-2026  · 🔒 Lokaal ▾   │  Bronnen (4)         │
│              │                                       │ ┌──────────────────┐ │
│ + Nieuw      │  👤 Mag ik een dakkapel aan de        │ │[1] Bbl art. 2.29 │ │
│              │     achterkant zonder vergunning?     │ │ onder b  ●Geldend│ │
│ Vandaag      │                                       │ │ "een dakkapel in │ │
│  Dakkapel... │  § Waarschijnlijk wel, als hij aan    │ │ het achterdakvlak│ │
│  Bezwaar ... │    5 eisen voldoet [1]:               │ │ ..."   ↗ wetten  │ │
│              │    • plat dak [1]                     │ └──────────────────┘ │
│ Dossiers     │    • max. 1,75 m hoog [1]  ...        │ ┌──────────────────┐ │
│  Dakkapel... │  ⚠ Voorbehoud: monument? → art.2.30[2]│ │[2] Bbl art. 2.30 │ │
│              │  ➜ Check in de Vergunningcheck ↗      │ └──────────────────┘ │
│              │  [Maak conceptdossier]                │                      │
│ ⚙ Instellingen│ ┌───────────────────────────────┐   │                      │
│              │ │ Stel een vraag…           ⏎   │   │                      │
│              │ └───────────────────────────────┘   │                      │
│              │  Wetvia geeft informatie, geen advies.│                      │
└──────────────┴───────────────────────────────────────┴──────────────────────┘
```

- **Links:** gespreksgeschiedenis, standaard opgeslagen in IndexedDB in de browser (niets op de server) en dossiers.
- **Midden:** het chatgesprek. Citatienummers `[1]` zijn knoppen die de bijbehorende bron in het rechterpaneel markeren en scrollen.
- **Rechts:** het **bronnenpaneel**. Het is dicht tot de lezer op een artikelverwijzing of een bekeken bron klikt, en heeft een sluitknop. Bij een nieuw gesprek gaat het weer dicht. Een onzeker antwoord zonder verwijzingen toont de bekeken bronnen als chips. Per bron: regeling, artikel/onderdeel, statusbadge, het geciteerde fragment (gemarkeerd), "Bekijk op wetten.overheid.nl ↗" (JCI-deeplink) en "Geldig van … t/m …".
- **Mobiel (< 768 px):** de bronnen worden een bottom sheet die omhoog schuift bij een tik op `[1]`; de geschiedenis wordt een drawer.

## Belangrijke schermen en flows

### 1. Startscherm (leeg gesprek)
- Links uitgelijnd: de datum als label, een begroeting naar het tijdstip ("Goedemorgen", "Goedemiddag", "Goedenavond", "Goedenacht") en één zin uitleg: "Vraag naar Nederlandse wetten en regels. Wetvia zoekt in officiële bronnen en laat zien waar het staat."
- De kop "Waar staat dat in de wet?" staat gecentreerd en valt letter voor letter op zijn plek (uit bij `prefers-reduced-motion`). De peildatum staat in de kopregel.
- **Voorbeeldvragen** als pill-knoppen: de vraag, met daarachter het artikel waar het antwoord staat (bijvoorbeeld "art. 7:634 BW"). Elk artikel is gecontroleerd in de geïngeste tekst.
- Modus-schakelaar **🔒 Lokaal / ☁ Cloud (EU)** als segmented pill in het invoerveld, naast de verstuurknop. Bij de eerste keuze voor Cloud in een gesprek verschijnt een modal: "Uw vraag en de gevonden bronnen worden verwerkt door Scaleway (Parijs). Geen uploads." Annuleren laat de modus ongewijzigd en verstuurt geen vraag. Na akkoord worden modus, toestemmingsversie en tijdstip per gesprek in IndexedDB opgeslagen vóór een cloudverzoek. Cloudverzoeken bevatten alleen de huidige vraag en de gevonden bronnen; eerdere beurten blijven lokaal.

### 2. Antwoord met onzekerheid
- `status: onzeker` → een amberkleurig paneel met een stippelrand en de kop "Dit weet ik niet zeker.", gevolgd door de samenvatting van wat ontbreekt. Daaronder: wat Wetvia wél vond, plus waar het antwoord wél te vinden is (Omgevingsloket, gemeente, Juridisch Loket).
- `status: buiten_scope` → een neutraal grijs paneel met een verwijzing. Geen poging om toch te antwoorden.

### 3. Dossier-wizard (dakkapel)
Stapsgewijs, niet in de chat, want het gaat om gestructureerde data:
1. **Locatie:** adres → (fase 2) automatische lookup van monumentstatus/omgevingsplan; in de MVP vraagt Wetvia: "Is uw woning een monument of ligt hij in een beschermd stads- of dorpsgezicht? Ja / Nee / Weet ik niet".
2. **Plaats op het dak:** een illustratie met voor-, achter- en zijdakvlak om aan te klikken. Bij een zijdakvlak volgt "Grenst dit aan de straat of een openbaar pad?".
3. **Maten:** vijf velden met een schematische tekening die live meebeweegt (hoogte, afstand tot dakvoet, nok, zijkanten). Een rode of groene indicator per eis, met het artikel ernaast.
4. **Resultaat:** "Waarschijnlijk vergunningvrij" / "Waarschijnlijk vergunning nodig, want …" / "Dat kunnen we niet bepalen, omdat …", met een link naar de Vergunningcheck.
5. **Conceptdossier:** een preview + download (DOCX/PDF/Markdown) met projectomschrijving, toetsing per eis met citaat, checklist van stukken (tekeningen, foto's), open vragen en een disclaimer.

### 4. Instellingen
- Model: lokaal (Ollama-URL, modelnaam) / cloud (API-key, wordt alleen in de backend-env opgeslagen en nooit in de browser getoond).
- "Wis alle gesprekken" (lokaal).
- Over Wetvia: versie, bronnen + licenties, eval-cijfers van de huidige release.

## Visuele identiteit

| Element | Keuze |
|---|---|
| **Naam/merk** | **Wetvia**: "via de wet", de weg door de regels |
| **Logo** | In de app een woordmerk: "Wetvia" in Hanken Grotesk ExtraBold, zonder beeldmerk. Het §-favicon in `static/logo.svg` blijft tot er een nieuw beeldmerk is. |
| **Kleuren** | Canvas `#ECEBE7` (warm lichtgrijs) · Kaarten `#FFFFFF` · Tekst `#17181C` (inkt) · Gedempt `#5F6068` · **Accent `#3A5BFF`** (als tekst gemengd met inkt voor AA-contrast) · Lijnen inkt op 8% · Geldend `#2E7D4F` · Toekomstig `#2563EB` · Vervallen `#6B7280` · Voorstel `#7C3AED` · Waarschuwing `#B45309` op `#FEF3C7` |
| **Dark mode** | Geen. Wetvia is alleen licht. |
| **Vorm** | Witte zwevende kaarten op het canvas: zijbalk, kopbalk (pill), bronnenpaneel, invoerveld en dialogen (26 px radius, lijn van 1 px inkt op 8% plus zachte schaduw). Het gesprek staat los op het canvas in een gecentreerde kolom van max. 774 px. De zijbalk is in te klappen. Bronkaarten 18 px; knoppen en tabs als pill |
| **Typografie** | **Hanken Grotesk** (UI en uitleg; koppen zwaar en strak gespatieerd) + **Source Serif 4** voor geciteerde wettekst in het bronnenpaneel (onderscheid "wet" vs. "uitleg"). Beide OFL-licentie, self-hosted (geen Google Fonts-CDN, voor privacy) |
| **Iconen** | Lucide (ISC-licentie) |
| **Componenten** | shadcn-svelte (bits-ui) + Tailwind als basis. De vraag staat in een donkere bubbel rechts, het antwoord daaronder naast een rond weegschaal-icoon, met een knop "Kopieer". Artikelverwijzingen zijn pill-chips die de bron in het bronnenpaneel openen. In de zijbalk: "Nieuw gesprek" (⌘K of Ctrl+K), zoeken in gesprekken en "Hoe Wetvia antwoordt" |
| **Animaties** | De vallende begroeting op het startscherm, een veerkrachtige hover op knoppen en een highlight bij klik op een citaat (200 ms); uit bij `prefers-reduced-motion` |

## Microcopy (vaste teksten)

- Voettekst onder de invoer: **"Wetvia geeft juridische informatie, geen advies. Controleer altijd de bron. U praat met een AI-systeem."** (AI Act art. 50.)
- Onzeker: **"Dit weet ik niet zeker."** (Nooit "Helaas kan ik…".)
- Conclusie: altijd **"waarschijnlijk"** + de reden; nooit "U mag" of "U hoeft geen vergunning".
- Dossier-watermerk: **"CONCEPT, gemaakt met Wetvia (AI). Niet gecontroleerd door een deskundige."**

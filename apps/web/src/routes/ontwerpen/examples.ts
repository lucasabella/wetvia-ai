export const topics = ["Wonen & bouwen", "Werk & verlof", "Bezwaar & beroep"];
export const laws = [
  { title: "Besluit bouwwerken leefomgeving", id: "BWBR0041297" },
  { title: "Burgerlijk Wetboek Boek 7", id: "BWBR0005290" },
  { title: "Algemene wet bestuursrecht", id: "BWBR0005537" },
];

// Fragments from the BWB XML snapshots of 2025-01-01. Answers are fixed demo copy.
export const examples = [
  {
    topic: 0,
    title: "Dakkapel plaatsen",
    question: "Mag ik een dakkapel plaatsen zonder vergunning?",
    short: "Dat kan aan de achterkant, als de dakkapel aan vijf eisen voldoet.",
    explanation:
      "Dit geldt voor de omgevingsplanactiviteit aan de achterkant of aan een zijkant die niet naar openbaar toegankelijk gebied is gericht.",
    points: [
      "De dakkapel heeft een plat dak.",
      "De hoogte is maximaal 1,75 meter vanaf de voet van de dakkapel.",
      "De onderkant ligt meer dan 50 cm en minder dan 1 meter boven de dakvoet.",
      "De bovenkant blijft meer dan 50 cm onder de nok.",
      "Aan beide zijkanten blijft meer dan 50 cm tot de dakrand.",
    ],
    note: "Bij monumenten en beschermde stads- of dorpsgezichten gelden extra regels.",
    article: "2.29",
    part: "onder b",
    quote:
      "een dakkapel in het achterdakvlak of een niet naar openbaar toegankelijk gebied gekeerd zijdakvlak, als wordt voldaan aan de volgende eisen: 1°. voorzien van een plat dak; 2°. gemeten vanaf de voet van de dakkapel niet hoger dan 1,75 m; 3°. onderzijde meer dan 0,5 m en minder dan 1 m boven de dakvoet; 4°. bovenzijde meer dan 0,5 m onder de daknok; en 5°. zijkanten meer dan 0,5 m van de zijkanten van het dakvlak;",
  },
  {
    topic: 1,
    title: "Vakantiedagen",
    question: "Op hoeveel vakantiedagen heb ik recht?",
    short:
      "Het wettelijke minimum is vier keer uw wekelijkse arbeidsduur per jaar.",
    explanation:
      "Dat geldt als u het hele jaar recht op loon had voor alle afgesproken uren. Werkt u 32 uur per week, verdeeld over vier dagen van acht uur? Dan is dat 128 uur, dus 16 van uw werkdagen.",
    note: "Vakantie opbouwen en vakantie opnemen zijn twee aparte zaken.",
    article: "634",
    part: "lid 1",
    quote:
      "De werknemer verwerft over ieder jaar waarin hij gedurende de volledige overeengekomen arbeidsduur recht op loon heeft gehad, aanspraak op vakantie van ten minste vier maal de overeengekomen arbeidsduur per week of, als de overeengekomen arbeidsduur in uren per jaar is uitgedrukt, van ten minste een overeenkomstige tijd.",
  },
  {
    topic: 2,
    title: "Bezwaartermijn",
    question: "Hoe lang heb ik om bezwaar te maken?",
    short: "De algemene termijn voor bezwaar is zes weken.",
    explanation:
      "Dit is de hoofdregel uit de Algemene wet bestuursrecht. Controleer in het besluit welke termijn in uw situatie geldt en waar u het bezwaar moet indienen.",
    note: "De termijn begint meestal op de dag na de officiële bekendmaking.",
    article: "6:7",
    part: "",
    quote:
      "De termijn voor het indienen van een bezwaar- of beroepschrift bedraagt zes weken.",
  },
  {
    topic: 0,
    title: "Monument verbouwen",
    question: "Gelden er andere regels voor een dakkapel op een monument?",
    short:
      "Ja. De algemene uitzondering voor een dakkapel geldt niet op het monument zelf.",
    explanation:
      "Voor werk in, aan of op een beschermd monument blijft van artikel 2.29 alleen onderdeel a over. Controleer uw plan bij de gemeente.",
    note: "De gewone uitzondering voor dakkapellen staat in onderdeel b.",
    article: "2.30",
    part: "lid 1",
    quote:
      "Op een omgevingsplanactiviteit die wordt verricht in, aan of op een gemeentelijk monument, voorbeschermd gemeentelijk monument, provinciaal monument, voorbeschermd provinciaal monument, rijksmonument of voorbeschermd rijksmonument is alleen artikel 2.29, onder a, van toepassing.",
  },
  {
    topic: 1,
    title: "Vakantie opnemen",
    question: "Moet mijn werkgever mij vakantie laten opnemen?",
    short:
      "Ja, uw werkgever moet u ieder jaar de kans geven om uw wettelijke vakantie op te nemen.",
    explanation:
      "Dit gaat over het recht op vakantie. Of u op de gewenste dagen vrij kunt nemen, is een aparte vraag.",
    note: "Het wettelijke minimum hangt af van uw afgesproken arbeidsduur.",
    article: "638",
    part: "lid 1",
    quote:
      "De werkgever is verplicht de werknemer ieder jaar in de gelegenheid te stellen de vakantie op te nemen waarop de werknemer op grond van artikel 634 ten minste aanspraak heeft.",
  },
  {
    topic: 2,
    title: "Begin bezwaartermijn",
    question: "Wanneer begint de termijn voor bezwaar?",
    short:
      "De termijn begint meestal op de dag na de officiële bekendmaking van het besluit.",
    explanation:
      "Is het besluit op een maandag op de voorgeschreven manier bekendgemaakt? Dan begint de termijn volgens de hoofdregel op dinsdag. Controleer de instructies bij uw besluit.",
    note: "De algemene termijn voor bezwaar is zes weken.",
    article: "6:8",
    part: "lid 1",
    quote:
      "De termijn vangt aan met ingang van de dag na die waarop het besluit op de voorgeschreven wijze is bekendgemaakt.",
  },
];
export function sourceUrl(index: number) {
  const item = examples[index];
  return (
    "https://wetten.overheid.nl/jci1.3:c:" +
    laws[item.topic].id +
    "&artikel=" +
    item.article +
    "&g=2025-01-01"
  );
}

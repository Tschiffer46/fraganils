# Husregler för innehållet på Fråga Nils / Qvistig

Den här filen kompletterar `CLAUDE.md` i roten. Den gäller allt du gör i `kallkod/`: texter, ortnamn, mini-fakta, bilder och mallar. Reglerna har Martin och Nils kommit överens om. Bryt inte mot dem, inte ens om en ändring "bara" är städning.

## Texterna ändras på skrivbordet, inte här

Sedan bytet till skrivbordet ligger alla texter i en databas på servern. Nils och Martin ändrar dem på **https://fraganils.se/admin**, och ändringen syns direkt på sidan.

- **Ändra inte texterna i `kallkod/content/`.** Det som ändras där kommer inte ut på sidan. Det gäller ortnamn, limerickar, fundror, mini-fakta och de långa texterna.
- **Ber Martin om en textändring:** hjälp till med texten i chatten, enligt reglerna nedan, och be honom lägga in den på skrivbordet.
- **Vill du läsa de senaste texterna:** hämta grenen `innehall`. Den uppdateras varje natt när något har ändrats. Ändra aldrig något på den.
- **Stora ändringar i många texter på en gång:** ta upp det med Martin och Thomas i en issue först.
- **Det här ändras fortfarande med pull requests:** mallar, utseende, bilder i `static/` och `build.py`.

## Vem det handlar om

Nils Hörnqvist är 92 år, kärnfysiker och tidigare forskningschef inom försvarsforskningen (FOA), före detta fotbollsspelare i Friska Viljor och ortnamnsforskare på fritiden. Han skriver ortnamnsförklaringar, limerickar, fundror och mini-fakta. Hans motto är **Tänk själv!** Webbplatsen är hans. Vi bygger den åt honom.

**Varumärken:** Qvistig är huset, Nils funderingar och lekplats. Fråga Nils är tjänsten i huset: att fråga om och diskutera ortnamn. Adressen är fraganils.se nu och blir qvistig.se i version 2.0.

## 1. Lägg aldrig ord i Nils mun

- Nils texter återges **ordagrant**, med ett undantag: **uppenbara skrivfel rättas** (Martins beslut 22 december 2026). Nils skriver ofta på mobilen.
- **Uppenbara skrivfel som ska rättas:**
  - felstavade ord där det rätta ordet är givet av sammanhanget, till exempel "sitt mamm" som blir "sitt namn";
  - mellanslag före skiljetecken, och saknat mellanslag efter dem;
  - citattecken som saknas i ett par, och punkt som saknas sist;
  - förkortningar som skiljer sig från hur Nils brukar skriva dem, till exempel "lr" som blir "el.".
- **Rättas aldrig:**
  - ordval, meningsbyggnad, tolkningar och fakta;
  - äldre former och belägg (*Kyflinge*, *Kiøfflingh*), dialektord och gammal stavning;
  - Nils egna konventioner, till exempel ortnamn i VERSALER och hans egen kommatering;
  - allt där du är osäker. Fråga Martin i stället.
- Lista alltid varje rättning för Martin, med före och efter.
- Skriv aldrig ny text som om Nils skrivit den: inga påhittade citat, inga "Nils menar att …" och ingen ny limerick i hans namn.
- Bildtexter, beskrivningar och sammanfattningar ska bygga på det Martin har skrivit. Hitta inte på årtal, platser, namn eller resultat.
- Om en text verkar innehålla ett sakfel eller är inaktuell (till exempel "i år" i en text skriven för länge sedan): **ändra inte**. Säg det till Martin, så tar han det med Nils.

## 2. Frågeställarnas namn

Personer som skickat in frågor visas **så som de själva skrev sitt namn**. Det beslutade Nils den 20 december 2026. Filtret `fornamn` i `build.py` finns kvar men används inte med flit. Koppla inte på det igen och korta inte namn själv.

## 3. Skrivregler för ortnamn (fackets konvention)

Nils text lagras **som han skrev den**. Konventionerna nedan gäller bara för text som Martin ber dig skriva eller formatera. Ett visningslager som gör om texten automatiskt är planerat (version 1.1). Gör inte om befintlig text för hand.

| Vad | Skrivsätt | Exempel |
| --- | --- | --- |
| Nutida ortnamn | rak stil | Kävlinge |
| Namnled, ändelse | bindestreck | -inge, -köping |
| Betydelse | enkla citattecken | 'människorna vid …' |
| Äldre belagd form | kursiv, med årtal | *Kyflinge* 1300 |
| Rekonstruerad, ej belagd form | asterisk före | \*kuvl- |
| Språklig utveckling | > | *Kyflinge* > Kävlinge |

Experttolkningar som skiljer sig från Nils tolkning ska i framtiden döljas bakom knappen "Visa andra experttolkningar". Nils tolkning står alltid först.

Lägg **inte** ut namnens ålder ("namnet är troligen från …") förrän Nils har granskat tabellen "Namnens ålder enligt Nils".

## 4. Mini-fakta (`content/mini_fakta.json`)

- Varje faktum har `title`, `cat` och `text`, och `text` är Nils text ordagrant.
- Kategorier (`cat`): rymd, ord, historia, musik, bok, sport, film, kalender, kropp, allvar. Den inledande rubriken i versaler tas bort automatiskt. Sätt `"keep_head": true` om den ska stå kvar.
- `allvar` gäller allvarliga ämnen, till exempel krig och dödsfall. De visas utan illustration och visas inte i rutan "Visste du att …" på startsidan.
- Nya illustrationer läggs som SVG i `static/fakta/`, i samma enkla stil som de befintliga.

## 5. Bilder

- **AI-bearbetade bilder ska märkas i bildtexten:** "Färglagd bild." eller "Restaurerad bild.", eller "Tidningsurklipp, färglagd bild."
- Pressbilder och tidningsurklipp kräver fotografens eller tidningens tillstånd. Fråga Martin om det är klart innan en ny sådan bild läggs in.
- Fråga Martin vem som är med på bilden innan andra igenkännbara personer namnges.
- Tekniska krav på storlek och filnamn står i rot-`CLAUDE.md`.

## 6. Sidan Om Nils

- Skriv bara biografiska uppgifter som Martin har gett och som Nils har godkänt.
- Kalla inte Nils "professor". Hans roll var forskningschef på FOA, motsvarande professorsnivå inom försvarsforskningen.
- Nils forskningsarbete inom försvaret är delvis hemligstämplat. Skriv inget om det utöver det som redan står på sidan. Vad som får berättas bestämmer Nils.

## 7. Läsbarhet

Många läsare är äldre, Nils själv också. Gör aldrig text mindre eller blekare än i dag, och behåll hög kontrast. Om en ändring påverkar utseendet: säg i pull requesten vilken sida Martin ska titta på, gärna både i mobil och på stor skärm.

## 8. Innehåll eller kod?

- **Innehåll** (ortnamn, limerickar, fundror, mini-fakta) sköter Nils själv på skrivbordet. Skrivbordet använder samma format som filerna i `content/`. Ändra därför inte formatet, och inte hur `build.py` läser det, utan att Martin och Thomas vet om det.
- **Kod och utseende** (mallar, `build.py`, `site.css`, bilder) ändrar Martin via pull requests. Beskriv sådana ändringar extra tydligt.

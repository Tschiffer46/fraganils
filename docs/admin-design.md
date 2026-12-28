# Skrivbordet för Nils – designunderlag

Det här är det Martin och Nils har kommit fram till om skrivbordet (admin), efter ett test med Nils den 20 december 2026. Läs det innan du bygger eller ändrar något i admin.

- **Skisserna** i `docs/admin-design/` visar vad varje skärm ska göra. Namn, frågor och siffror i dem är påhittade exempel.
- **Reglerna i avsnitt 1–2 går före skisserna.** Om en skiss bryter mot en regel, till exempel med liten text eller två spalter, gäller regeln.
- Hur assistenten ska bete sig står i `docs/forskningsassistent-instruktion.md`.

Skrivet av Martins Claude, godkänt av Martin.

## 1. Vem det är för

Nils är 92 år. Han är kärnfysiker och har forskat på ortnamn i årtionden. Han är skarp och upptäcker varje motsägelse: i testet såg han direkt att en text talade om en "röd knapp" i en gul ruta.

- Han arbetar vid en **stor, bred skärm**.
- Han drivs som den som löser korsord. **Belöningen är att se att det fungerar och används**, inte beröm.
- Förtroende byggs med **konkreta, välgrundade iakttagelser**, aldrig med smicker.
- Han **publicerar själv, direkt**. Ingen granskar honom.
- Mål: omkring 10 besvarade frågor i månaden. Upp till 10 i veckan går bra.

## 2. Regler som gäller alla skärmar

| Regel | Varför |
| --- | --- |
| **All text minst 24 px**, även knappar, etiketter, tidsstämplar och små hjälptexter. Rubriker större. | Inget får bli "myrspår". |
| **Hög kontrast.** Ingen ljusgrå text på ljus bakgrund. | Samma skäl. |
| **En spalt, mitt på skärmen.** Inga sidospalter med viktiga saker. | Allt ska synas där blicken redan är. |
| **Inga flikar.** Visa i stället saker under varandra, eller med en stor knapp "Visa alla". | Flikar döljer saker. |
| **Det syns när sidan fortsätter.** En fast rad längst ner med stora knappar, ↑ Uppåt och ↓ Ner. Nästa del sticker upp en bit, och längst ner står "Här slutar sidan". | Annars ser skärmen färdig ut fast det finns mer. |
| **Stora knappar** med ikon och tydlig text. Inget som bara syns när man håller musen över. | Lätt att träffa och förstå. |
| **All kommunikation i text på skärmen.** Assistenten pratar aldrig med ljud. Nils kan prata (tal blir text i anteckningsblocket) eller skriva. | Krav från Nils. |
| **Inget raderas.** Allt sparas som en ny version, och "Ångra" finns alltid. Ortnamn och platser tas aldrig bort, de markeras. | Inget ska kunna försvinna av misstag. |
| **Öppnas av sig själv** när datorn startar, och han är inloggad hela tiden (inloggningslänken gäller ett år). | Ingen tröskel för att komma igång. |
| **Nils text publiceras ordagrant.** Ingen omformulering. Uppenbara skrivfel visas markerade före publicering, och Nils rättar dem med ett klick. | Det är hans röst, men skrivfel från mobilen ska inte synas. |
| **Frågeställare visas med namnet så som de skrev det.** E-postadresser visas aldrig. | Nils beslut 20 dec. |

## 3. Forskningsassistenten

- En tecknad ung forskare i labbrock, som **sitter ovanpå varje ruta där den pratar**. Den kan hoppa till och blinka när den vill ha uppmärksamhet, men utan rörelse om datorn är inställd på minskade animationer.
- Rubriken på dess rutor är **"Din forskningsassistent"**. Den heter så, inget annat namn.
- **Bara Nils ser den.** Det står i gränssnittet: "Bara du ser mig."
- Den **pratar bara om det som faktiskt syns** på skärmen. Säger den "den röda knappen" måste det finnas en röd knapp.
- Den **skriver aldrig Nils tolkning** och publicerar inget utan hans ja.
- Den skiljer alltid på **HITTAT** (med källa) och **FÖRSLAG**. Hittar den inget säger den "Jag hittade inget belägg". Den gissar aldrig.
- Den **får säga emot** när den har goda skäl, och **fråga av okunnighet**. Den berömmer aldrig.
- **Anteckningsblocket** (gult) visar det Nils har sagt eller skrivit, så att han kan läsa och rätta.

## 4. Skärmarna

### 4.1 Startsidan · `admin-design/start.jpg`

![Startsidan](admin-design/start.jpg)

- **Statistikrad** högst upp: läsare, besök och sidvisningar senaste 7 dagarna, samt "3 av 10 frågor denna månad". Plus en rad som visar effekt, till exempel "Ditt svar om Köttkulla har lästs 43 gånger den här veckan". Den visar att det han gör används.
- **Hälsning** från assistenten: "Hej Nils! Vad vill du göra idag?" och vad som väntar.
- **Fem stora knappar**: Gå till inkorgen (med antal), Lägg till ett nytt ortnamn, Skriv en limerick eller en fundra, Lägg till ett mini-faktum, Skicka en fråga till Martin.
- **Prata med mig** och anteckningsblocket.

### 4.2 Första inloggningen · `admin-design/intro.jpg`

![Introduktion](admin-design/intro.jpg)

Assistenten presenterar sig i fem steg. Den visar direkt att den har läst hans texter, med en konkret iakttagelse: under -köping står "800–900 fvt", menar han efter vår tideräkning? Nils kan välja "Senare".

### 4.3 Inkorgen · `admin-design/inkorg.jpg`

![Inkorg](admin-design/inkorg.jpg)

- Tre grupper under varandra: **Nya frågor**, **Kommentarer att granska** och **Besvarade**.
- Varje fråga visar namn, ort, frågan ordagrant och **Svara** / **Spara till senare**.
- **Namnet finns redan:** "Du har redan svarat på Kävlinge (2020)". Knapparna är **Skicka länken** och **Lägg till i svaret**. Vilken plats frågan gäller väljs som i 4.6.

### 4.4 Lägg till ett namn · `admin-design/laggtill.jpg`

![Lägg till ett namn](admin-design/laggtill.jpg)

- Nils skriver eller pratar fritt, **som han alltid har skrivit**.
- Assistenten plockar ut **namn, plats, gamla stavningar och källa** ur texten. Nils godkänner varje del.
- Platsen matchas mot Lantmäteriets register: "Är det rätt plats?"
- "Kort sagt" är ett förslag på en kort sammanfattning, som Nils kan använda eller skriva om.
- Om texten nämner ett namn som saknar egen sida, till exempel SIGFAST, säger assistenten det.
- **Förhandsvisa sidan** och **Publicera**.

### 4.5 Underlag inför ett namn · `admin-design/underlag.jpg`

![Underlag](admin-design/underlag.jpg)

- **Fyra steg som i skissen**, inte en träfflista. De ligger under varandra med varsin rubrik, alltid i samma ordning. Se `docs/forskningsassistent-instruktion.md`.
  1. **Gamla stavningar** och hur de kopplas till ordbildningen när namnet skapades.
  2. **Terrängen**, med en **topografisk karta** direkt i steget, centrerad på platsen. Höjdkurvor, sankmark och vattendrag ska vara lätta att utläsa. Kartan går att zooma och förstora. En vägkarta räcker inte.
  3. **Vad källorna säger.** Nils slår av och på steget med knappen **Visa vad källorna säger**. Det är en hjälp, inte ett prov. Valet sparas tills han ändrar det.
  4. **Hypoteser**, härledda ur steg 1–3.
- **Assistentens egna tankar** ligger i en egen ruta efter de fyra stegen, tydligt märkt FÖRSLAG, så att de inte blandas ihop med beläggen.
- **Varje steg ligger i en egen numrerad ruta**, och nedåtknappen säger vart den går, till exempel "↓ Ner till steg 3". "Assistentens egna tankar" har ingen siffra. Skissen `admin-design/steg.jpg` visar hur (kartan i den är påhittad).
- **Hela svaret skrivs på en enda sida**, se 4.12.
- **Skrivrutan för Nils tolkning finns på samma sida**, så att han kan se stavningar och karta medan han skriver.
- "Starkaste invändningen mot din tolkning" och olika ålder för olika hypoteser.
- **Det är ett samtal.** Under underlaget finns en ruta där Nils kan fråga vidare eller pröva en idé ("Vad tror du om att efterleden kommer från …?"). Assistenten svarar i samma tråd och minns den, och tråden sparas med namnet så att han kan fortsätta en annan dag (se Pågående arbete). Snabbknappar: Ge mig den starkaste invändningen · Finns det fler tolkningar? · Leta parallella namn i trakten · Slå upp ett ord i Rietz eller Söderwall.
- **Assistenten behöver riktiga källor som verktyg**, annars blir det gissningar: Lantmäteriets ortnamnsregister och karta (finns redan), Söderwalls ordbok (öppna data hos Språkbanken), Rietz dialektlexikon (på Projekt Runeberg), Isofs ortnamnsregister, SAOB och webbsökning.
- Slutar alltid med **"Vad tror du, Nils?"**.

### 4.6 Namnsidan i redigeringsläge · `admin-design/namn.jpg`

![Namnsida](admin-design/namn.jpg)

Skissen har två spalter. Bygg den i en spalt (regel 2).

- **Ändra text**, **Lägg till i tolkningen** och **Lägg till en gammal stavning**.
- **Namnet genom historien** visar gamla stavningar på en tidslinje. Rutan om namnets ålder ska **inte** visas publikt förrän Nils har granskat åldrarna.
- **Alla platser som heter X** (svar på issue om ursprung):
  - Överst står **huvudposten**, den plats Nils förklarar.
  - Varje annan plats har tre knappar: **Samma ursprung / Annat / Vet ej**.
  - Visa **15 först**, i den här ordningen: huvudposten, platser som nämns i Nils text, platser han redan har markerat, och sedan resten (tätort före by före gård, och sedan närmast huvudposten). Därefter **Visa alla** och **Markera alla som samma ursprung**.
  - En karta visar platserna. Det är viktigast för namn som Berga.
  - Besökaren ser inte knapparna, men till exempel "Förklaringen gäller också: …".
- **En ny fråga om samma namn:** Nils väljer vilken plats den gäller.
  - Platsen är *Samma ursprung*: svaret läggs under det som redan står.
  - Platsen är *Annat*: platsen får en egen sida, till exempel `/ortnamn/berga-uppland/`.
  - Befintliga adresser ändras aldrig.
- **Publikt:** andra experters tolkningar döljs bakom en stor knapp, **"Visa andra experttolkningar"**. Nils tolkning står alltid först.

### 4.7 Ortnamn A–Ö · `admin-design/ao.jpg`

![A–Ö](admin-design/ao.jpg)

- Lista eller karta, plus en sökruta som hittar alla namn.
- Ordning: först namn med nya frågor eller kommentarer, sedan de Nils själv ändrade senast, sedan resten A–Ö.
- "12 namn saknar en säker plats på kartan. Vill du peka ut dem?"

### 4.8 Mini-faktum · `admin-design/fakta.jpg`

![Mini-faktum](admin-design/fakta.jpg)

- Nils skriver eller pratar. Assistenten föreslår **rubrik** och **bildkategori**: rymd, ord, historia, musik, bok, sport, film, kalender, kropp eller allvar.
- Kategorin **allvar** (krig, dödsfall) får ingen illustration och visas inte i "Visste du att …" på startsidan.
- **Faktakoll:** ✓ för det som har en källa, och ? med en fråga för det som är osäkert. Assistenten ändrar aldrig texten.
- **Förhandsvisa** och **Publicera**.

### 4.9 Limerick och fundra (ingen skiss)

Samma mönster som mini-fakta. Texten publiceras ordagrant. En limerick kan kopplas till ett ortnamn och visas då också på namnsidan. Därefter förhandsvisa och publicera.

### 4.10 Skicka en fråga till Martin (ingen skiss)

En stor textruta och en knapp **Skicka**. Det blir ett mejl till Martin. Bekräfta tydligt att det har skickats.

### 4.11 Skyltarna mellan sajten och skrivbordet · `admin-design/skyltar.svg`

![Skyltarna](admin-design/skyltar.svg)

- **På sajten** håller assistenten i en skylt med en liten bild av skrivbordet, texten **Till skrivbordet** och en pil åt höger. Den visas bara för den som är inloggad.
- **På skrivbordet** håller assistenten i en skylt med en liten bild av sajten, texten **Till Qvistig** och en pil åt vänster.
- Överst på varje sida, alltid på samma plats. Hela skylten är klickbar. Text minst 24 px.

### 4.12 En sida för att svara och skriva · `admin-design/svara.jpg`

![En sida](admin-design/svara.jpg)

Samma sida används när Nils svarar på en fråga och när han skriver om ett ortnamn på eget initiativ. Den ersätter de separata sidorna i 4.3–4.5 där de skiljer sig.

- **Inga mellansteg.** "Svara" i inkorgen, eller ett ortnamn och **Forska och skriv**, leder direkt hit. Assistenten börjar ta fram de fyra stegen av sig själv. Nils kan skriva under tiden.
- **Överst** ligger frågan kvar när man scrollar. Utan fråga står namnet och platsen där.
- **Rutan är bara för Nils text.** Den heter "Ditt svar till [namn]" eller "Din text om [ortnamnet]", sparas automatiskt och töms aldrig.
- **Tre knappar:** "Publicera och skicka svaret till [namn]" (eller "Publicera på sidan"), "Ställ en fråga till Assistenten" och "Spara och fortsätt senare".
- Den första visar hur det blir, och Nils godkänner innan något publiceras.
- "Ställ en fråga till Assistenten" öppnar en liten ruta, "Diskutera ditt svar med Assistenten" (eller "Diskutera din text med Assistenten").

## 5. I vilken ordning

1. Svara på frågor från besökare (inkorgen och namnsidan).
2. Lägga in ortnamn, limerickar, fundror och mini-fakta, utan assistent.
3. Forskningsassistenten.

## 6. Öppna frågor

- Ska den som har frågat få svaret på mejl, eller räcker det att det publiceras? Martin bestämmer.
- Säkerhetskopia: sparar servern en kopia av innehållet till GitHub, till exempel varje natt, så att historiken finns kvar?

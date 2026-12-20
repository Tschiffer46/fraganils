# Fråga Nils / Qvistig – webbplatsen, version 1

Till Thomas. Allt som behövs för att lägga upp den publika webbplatsen på en vanlig webbhotell- eller servermiljö.

## Kort

- **Huvudadress:** https://fraganils.se
- **qvistig.se** skickas vidare (301) till samma sida på fraganils.se. Sökvägarna är identiska, så gamla länkar fungerar.
- **Ren statisk webbplats:** HTML, CSS, lite JavaScript, bilder. Ingen databas, inget serverspråk behövs.
- Alla interna länkar är relativa, så webbplatsen fungerar även i en undermapp eller på en testadress.

## Mappar

| Mapp | Innehåll |
| --- | --- |
| `webbplats/` | Färdigbyggd webbplats. Ladda upp innehållet till webbroten för fraganils.se. 361 sidor. |
| `server/` | Inställningsexempel: `.htaccess` för Apache (fraganils.se och qvistig.se) och motsvarande för nginx. |
| `kallkod/` | Källan som webbplatsen byggs från: innehåll (JSON/text), mallar, stilar, bilder och byggskriptet. |

## Lägga upp

1. Ladda upp **innehållet** i `webbplats/` till webbroten för fraganils.se.
2. Aktivera HTTPS (till exempel Let's Encrypt) för fraganils.se, www.fraganils.se, qvistig.se och www.qvistig.se.
3. Lägg in omdirigeringen för qvistig.se → fraganils.se (se `server/`).
4. Peka domänerna mot servern:
   - **fraganils.se** – ägs av Martin.
   - **qvistig.se** – ligger i dag hos Loopia och är registrerad på Martins brorson. Den pekar nu på den gamla sidan (qvistig.pages.dev) via vidarebefordran. Antingen ändrar brorsan DNS enligt dina uppgifter, eller så görs först ett innehavarbyte till Martin i Loopias kundzon.
5. Felsidan är `404.html`. Låt servern visa den för sidor som saknas.

## Kontrollera efter uppläggning

- `https://fraganils.se/` – startsidan med sök.
- `https://fraganils.se/ortnamn/kavlinge/` – en namnsida med tidslinje.
- `https://fraganils.se/mini-fakta/` och `/om-nils/` – kort och foton.
- `https://qvistig.se/ortnamn/kavlinge/` – ska hamna på samma sida på fraganils.se.
- `https://fraganils.se/sitemap.xml`, `/robots.txt` och `/llms.txt` – för sökmotorer och AI-tjänster.

Därefter: lägg in fraganils.se i Google Search Console och Bing Webmaster Tools, och skicka in `sitemap.xml`.

## Frågeformuläret (tillfällig lösning)

Det finns ännu ingen server-del. Formuläret på `/fraga/` öppnar därför besökarens e-postprogram med frågan ifylld, till den tillfälliga adressen i `kallkod/content/site.json` (`email`). Adressen står inte i klartext i HTML-koden.

När det finns en mottagare för formuläret: ändra `data-mode="mailto"` till `data-mode="post"` i `kallkod/templates/fraga.html` och låt formuläret posta till er adress (i dag `/api/fraga`). Fälten heter `typ` (fraga/kommentar), `namn`, `var`, `mer`, `fornamn` och `epost`.

## Bygga om efter ändringar

```
cd kallkod
pip install -r requirements.txt
python3 build.py            # skriver till kallkod/dist/
```

Ändra innehåll i `content/` (ortnamn, texter, mini-fakta), utseende i `templates/` och `static/site.css`. Huvudadressen sätts i `build.py` (`BASE_URL`) och används i kanoniska länkar, sitemap och strukturerad data.

## Fas 2 – inte med i det här paketet

Följande behöver en server-del och byggs i nästa steg. Skisserna finns på designytan som Martin har:

- Nils inloggning (utan lösenord) med startsida, inkorg och redigering i sidorna.
- Mottagning av frågor och kommentarer, med e-postavisering till Nils.
- Forskningsassistenten (AI) med källkontroll.
- Statistik utan kakor, kartor med alla platser, appen med Siri-genväg.

## Att veta

- Bilderna på Om Nils är familjens. Två är färglagda och en är restaurerad, vilket står i bildtexterna. Pressbilder kan behöva fotografens tillstånd.
- Texterna är Nils egna och återges ordagrant; bara visningen är modern.

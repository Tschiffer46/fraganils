# Testversionen med skrivbord för Nils

En separat instans på **test.fraganils.se**. Dagens sajt på fraganils.se (containern `fraganils`, grenen `main`) påverkas inte.

## Så fungerar den

- Texterna ligger i en SQLite-databas på servern, i samma format som `kallkod/content/`. Databasen fylls med en kopia första gången den startar.
- När något publiceras byggs sajten om med `kallkod/build.py`, kontrolleras med `scripts/kontrollera.py` och byts i ett steg. Går bygget inte igenom sparas ingenting.
- Mallar, stilar och bilder kommer från repot. De ändras som vanligt via pull requests.
- Besökarnas frågor och e-postadresser finns bara i databasen på servern.
- Ingen har lösenord. Man loggar in med en engångslänk per enhet. Inloggningen förnyas när den används och går ut efter ett drygt år (400 dagar) utan besök. Under Skötsel ser man inloggade enheter och kan logga ut dem.
- Texterna kopieras varje natt till grenen `innehall-test` (`innehall` i skarpt läge) i samma format som `kallkod/content/`. Grenen är bara till för läsning. Frågor, e-postadresser, anteckningar och samtal med assistenten följer aldrig med.
- Anteckningar och samtal med assistenten visas bara för den som skrev dem.
- Platserna med samma namn kommer från Lantmäteriets ortnamnsregister och läses in en gång (se nedan). Nils markeringar sparas i `ortnamn.json` under `platser`, tillsammans med hans text. "Förklaringen gäller också" läggs till i mallen `namn.html` när sajten byggs.
- Statistiken räknar lästa sidor och besök per dag, utan kakor och utan uppgifter om besökaren.
- I testläge (`TESTLAGE=1`) är hela sajten låst, osynlig för sökmotorer och skickar inga mejl till Nils eller besökare.

| Fil | Vad |
| --- | --- |
| `server.py` | sajten, formuläret, inloggning och API:t under `/admin/api/` |
| `innehall.py` | läser och ändrar texterna |
| `lagring.py` | databasen, bygget, ångra |
| `assistent.py` | forskningsassistenten (kräver `ANTHROPIC_API_KEY`) |
| `platser.py` | platserna ur Lantmäteriets register och Nils markeringar |
| `kopia.py` | nattlig kopia av databasen på servern och av texterna till GitHub |
| `admin/` | skrivbordet: ren HTML, CSS och JavaScript (Martin får slå ihop ändringar här själv) |

## Designen

Skrivbordet följer `docs/admin-design.md`. Det här skiljer sig eller återstår:

- Registret skiljer inte på by och gård. Tätorter kommer först, sedan övrig bebyggelse.
- "Läsare" visas inte i statistiken, bara besök och lästa sidor. Att räkna personer kräver kakor eller IP-adresser.
- Återstår: tal till text, introduktionen vid första inloggningen, underlagsvyn (4.5), att assistenten plockar ut uppgifter ur fri text (4.4), faktakoll i mini-fakta (4.8), kartan i A–Ö (4.7) och knappen "Visa andra experttolkningar".

## Platser från Lantmäteriet

Produkten heter "Ortnamn Nedladdning, vektor", är avgiftsfri och beställs i Geotorget. Filen (GeoPackage, gärna zippad) läses in så här, från datorn där den ligger:

```
ssh deploy@89.167.90.112 'docker exec -i fraganils-test python -m app.platser' < ortnamn.gpkg
```

Listan ligger i `/data/platser.db`. Den kan alltid läsas in på nytt och säkerhetskopieras inte. Ange "© Lantmäteriet" där platserna visas.

## Provköra och testa

```
pip install -r app/requirements.txt
python3 -m unittest app.test_app
python3 -m app.test_skrivbordet   # öppnar sidorna i Chrome, kräver playwright
OSAKER_KAKA=1 BAS_URL=http://localhost:8000 gunicorn -b 127.0.0.1:8000 --threads 8 app.server:app
OSAKER_KAKA=1 BAS_URL=http://localhost:8000 python3 -m app.server lank Martin
```

## På servern

Servern uppdaterar sig själv några minuter efter att något har slagits ihop i `testversion-admin` (skrivbordet) eller `main` (mallar, utseende och bilder). `uppdatera.sh` körs av cron varannan minut och startar `installera.sh` när det finns något nytt. Senaste körningen står i `~/fraganils-test.log`. Den nya versionen provstartas först. Fungerar den inte ligger den gamla kvar. Efter tre misslyckade försök väntar den på nästa sammanslagning.

- **Vem får slå ihop:** bara ändringar i `app/admin/` går att slå ihop utan Thomas. Rör en ändring något annat blir `kontrollera-testversionen` röd, och då är det Thomas som slår ihop genom att gå förbi regeln `skydda-testversionen`. Det skyddar mot misstag, inte mot någon som medvetet ändrar själva kontrollen.
- **Stäng av:** `crontab -e` på servern och ta bort raden med `uppdatera.sh`. Nästa körning av `installera.sh` lägger tillbaka den.
- **Efter bytet:** samma container är fraganils.se, och den fortsätter att uppdatera sig själv. Varje uppdatering ger några sekunders avbrott.

`installera.sh` går också att köra för hand. Texter och frågor ligger kvar vid en uppdatering.

- Ny inloggningslänk: `docker exec fraganils-test python -m app.server lank Thomas`
- Börja om med en färsk kopia av texterna: `cd ~/fraganils-test/app && docker compose down -v`, kör sedan `installera.sh`. Det raderar allt i testversionen.

## Flytten till fraganils.se

Görs när Martin och Nils har provat. Martins villkor: Nils har provat själv, texterna kopieras till GitHub varje natt, frågeställaren får svar på mejl, gamla adresser fungerar och `CLAUDE.md` är uppdaterad.

1. Fyll i mejlinställningarna, `AVISERING_TILL` och `MARTIN_EPOST` i `.env`. `SMTP_FRAN` är `Fråga Nils <svar@fraganils.se>`.
   - Svar till svar@fraganils.se vidarebefordras till Nils med en regel på mejlservern.
   - Aviseringen om en ny fråga säger att Nils ska svara via länken. Svarar han på mejlet ändå går det till `MARTIN_EPOST`.
2. `bash ~/fraganils-test/app/byt.sh` på servern visar vad som byts och tas bort. Med `--gor` görs det: databasen kopieras, provdata, påbörjade texter och inloggningar tas bort, texterna hämtas från `main`, testläget stängs av och den nya sajten kontrolleras. Besökarna ser fortfarande den gamla sajten.
3. I Nginx Proxy Manager, för värdarna fraganils.se (med www) och qvistig.se (med www): **Forward Hostname** `fraganils-test`, port `8000`, och stäng av **Cache Assets** och **Block Common Exploits**, som för test.fraganils.se. Servern skickar själv vidare från www, qvistig.se och test.fraganils.se.
4. Går något fel: ändra tillbaka till `fraganils` och `80`. Den gamla containern ligger kvar. Det som har skrivits på skrivbordet finns kvar i databasen.

Inloggningarna gäller per adress, så alla behöver en ny länk efter bytet. Databasen kopieras varje natt till Hetzner av `scripts/backup-databases.sh` i repot server-maintenance.

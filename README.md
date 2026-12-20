# Fråga Nils – fraganils.se

Webbplatsen med Nils Hörnqvists ortnamn, limerickar, fundror och mini-fakta.

- **Live:** https://fraganils.se (qvistig.se skickas vidare hit)
- **Förhandsvisning av senaste ändringsförslaget:** https://preview.fraganils.se

## Hur ändringar går till

1. Be Claude (på claude.ai/code, med det här repot valt) om en ändring med vanliga ord.
2. Claude gör ändringen på en egen gren och öppnar en **pull request** (ett ändringsförslag).
3. GitHub bygger sajten och kontrollerar den automatiskt. Efter någon minut blir det en grön bock och en länk till förhandsvisningen.
4. Ser det bra ut klickar du **Merge pull request**. Då publiceras det på fraganils.se inom ett par minuter.

Inget går ut på riktigt förrän du klickat Merge, och varje tidigare version finns kvar och kan återställas.

## För den som är nyfiken

- `kallkod/`: innehåll, mallar, bilder och byggskriptet
- `scripts/kontrollera.py`: kontrollen som körs på varje ändringsförslag
- `.github/workflows/`: bygg- och publiceringsflödet (Thomas)
- `server/`: serverinställningar (Thomas)
- `docs/LASMIG-v1.md`: beskrivningen som följde med version 1


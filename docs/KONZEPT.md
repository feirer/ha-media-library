# Konzept WatchDB

Stand: 26.12.2026. Schritte 1 bis 6 sind umgesetzt, 7 und 8 noch offen.

## Entscheidungen

- **Eigene Seite in der Seitenleiste** plus kleine Karte für „Fluvy · Zuhause“.
- **Startseite „Heute Abend“:** ein großer Vorschlag, darunter Posterreihen, Suche als Symbol.
- **Titelseite als Bühne:** großes Bild mit Poster und Aktionen, darunter Reihe, Besetzung und Ähnliches.
- **Fernseher:** Wohnzimmer bekommt zuerst ein Google-TV-Gerät mit eigenem TV-Modus. Das Schlafzimmer bleibt beim App-Start über LG webOS.

Diese Punkte sind Empfehlungen, denen nicht widersprochen wurde:

- Poster zeigen Titel und Anbieter.
- „Gesehen“ gilt bei Serien pro Staffel, nicht pro Episode.
- Ein Titel kann Blu-ray und digital zugleich sein.
- Dienste: frei wählbar aus allen, die TMDB für das Land kennt, auch kostenlose.
- Der TV nutzt einen eigenen HA-Benutzer ohne Adminrechte, dem eine Bibliothek zugewiesen wird.

## Seitenstruktur

| Adresse | Inhalt |
|---|---|
| `/film-serien` | Heute Abend |
| `/film-serien/discover` | Entdecken mit Filtern |
| `/film-serien/person/…` | Person mit Infos, Filmen und Serien |
| `/film-serien/library` | Merkliste, Gesehen, Besitz |
| `/film-serien/search` | Suche |
| `/film-serien/movie/ID`, `/film-serien/tv/ID` | Titelseite |
| `/film-serien/screen/…` | dieselben Inhalte im TV-Modus |

## Ansichten

### Heute Abend

- Vorgeschlagen werden ungesehene Titel der Merkliste, die bei den eigenen Diensten laufen oder im Besitz sind.
- Der Vorschlag bleibt den ganzen Tag gleich, nur „Anderer Vorschlag“ wechselt ihn.
- Ist die Merkliste leer, kommt ein beliebter Titel der eigenen Dienste, klar so beschriftet.
- Höchstens vier Reihen: Merkliste jetzt streambar, Beliebt bei deinen Diensten, Neu erschienen, Ähnlich wie zuletzt gesehen. Leere Reihen verschwinden.
- Der Hauptknopf nennt das Ziel („Im Wohnzimmer öffnen“). Das Gerät merkt sich die letzte Wahl. Eine App startet nur nach einem Klick.

### Entdecken und Suche

- Entdecken filtert nach Anbieter, Film/Serie, Genre, Jahr, Bewertung, Ungesehen und Besitz.
- Die Textsuche filtert nur die bereits geladenen Treffer.

### Titelseite

- Bühne: großes Bild, Poster, Aktionen. Fehlt das Bild, bleibt eine ruhige Fläche.
- Darunter: Beschreibung, Reihe (Filme) oder Staffeln (Serien), Besetzung, Ähnliches.

### Bibliothek

- Eine Seite mit drei Umschaltern: Merkliste, Gesehen, Besitz. Sortierung nach „zuletzt hinzugefügt“.

### TV-Modus

- Vier Bereiche: Heute Abend, Merkliste, Entdecken, Suche. Je Ansicht ein Hauptknopf.
- Pfeiltasten bewegen einen deutlichen Rahmen, OK öffnet, Zurück geht eine Ebene zurück und stellt den Fokus wieder her.
- Eigene Adresse statt Erkennung über die Bildschirmgröße.

### Einstellungen

- Im normalen HA-Dialog in vier Gruppen: Land und Sprache, Dienste, Fernseher und TV-Modus, Benachrichtigungen.
- Je Dienst der App-Name für LG und der Link für Android TV. Fehlt er, gibt es keinen Knopf zum Öffnen.
- Oberfläche auf Deutsch oder Englisch nach dem HA-Profil, Titel und Beschreibungen in einer eigenen Sprache.

TMDB und JustWatch werden in der Fußzeile als Quelle genannt.

## Komponenten

| Komponente | Aufgabe |
|---|---|
| App-Rahmen | Kopfzeile, Navigation, Adressen |
| Bühne | Startseite und Titelseite |
| Poster | Bild, Titel, Anbieter, Status |
| Reihe / Raster | Poster anordnen |
| Ziel-Knopf | Raum oder Browser, zeigt „TV ist aus“ |
| Status-Knöpfe | Merken, Gesehen, Besitz |
| Filterleiste | Leiste oder Auswahl von unten |
| Staffelliste | Gesehen pro Staffel |
| Zustände | Laden, leer, Fehler |
| Fokus-Steuerung | Pfeiltasten im TV-Modus |

Technik: Lit als mitgelieferte Datei, ohne Build-Schritt. Farben, Radien und Abstände kommen aus den
`--fluvy-*`-Variablen, mit den Home-Assistant-Variablen als Ersatz. Kein Fluvy-Code (GPL-3.0) wird kopiert.

## Regeln je Gerät

| | Desktop | iPad | TV |
|---|---|---|---|
| Poster pro Reihe | 6 bis 8 | quer 5 bis 6, hoch 4 | 6 |
| Bedienung | Maus, Tastatur | Touch, ab 44 px | Pfeiltasten, OK, Zurück |
| Beschreibung | ganz | aufklappbar | 3 Zeilen |
| Ziel | Raum oder Browser | Raum oder Browser | dieser Fernseher |
| Trailer | im Fenster | im Fenster | YouTube-App |

## Bekannte Grenzen

- Der LG-Browser taugt nicht als TV-Modus: webOS 3.x hat Chromium 38, webOS 5.x Chromium 68. Home Assistant verlangt mindestens Chrome 67.
- Im TV-Modus fehlen die Auswahllisten für Genre, Jahr, Bewertung und Sortierung sowie der Besitz.
- Einzelne Titel öffnen ist nur für Netflix auf Google TV dokumentiert und braucht die Netflix-Nummer des Titels.
- Kein „Weiterschauen“: Die Dienste geben den Fortschritt nicht weiter, nur ein eigener VOD Tracker kennt ihn. Ist er eingerichtet, zeigt die Startseite „Angefangen“.
- „Neu bei Netflix“ geht nicht, nur „Neu erschienen, bei deinen Diensten“.

## Umsetzungsreihenfolge

1. **Fehler beheben:** Seriendetails, Sprung aus der Merkliste, ignoriertes Land, langsames Laden, Neuladen der Integration. Dazu Tests.
2. **Datenmodell:** Datum für gemerkt/gesehen, mehrere Besitzarten, Staffeln. Vorhandene Einträge werden übernommen.
3. **Backend:** Entdecken, Collections, Trailer, Staffeln, Tagesvorschlag, Einstellungen für die TVs.
4. **Seite und Titelseite.**
5. **Heute Abend und Bibliothek.**
6. **Entdecken und Suche.**
7. **Kleine Karte für „Fluvy · Zuhause“:** der Vorschlag für heute Abend. Sie ersetzt die alte Karte.
8. **TV-Modus** unter `/film-serien/screen`, oder immer für den TV-Benutzer aus den Einstellungen. Apps startet Home Assistant über „Android TV Remote“. Auf einem echten Google-TV-Gerät noch zu testen.
9. **Einstellungen und Englisch:** alle Dienste des Landes, App-Namen, Gruppen, zweite Sprache.
10. **Filmabend, neue Staffeln, Assistenten:** Knopf startet App und Szene, Meldung bei neuen Staffeln, Aktionen zum Suchen und Merken, Tipps auf der Startseite.
11. **Logo:** Popcornbecher, selbst gezeichnet. `logo.svg` für große, `icon.svg` und `dark_icon.svg` für kleine Größen im hellen und dunklen Design, einfarbig in der Seitenleiste.
12. **VOD Tracker, optional:** eigener Verlauf als Quelle für „gesehen“, mit Vorschau. Beschrieben in [VOD-TRACKER.md](VOD-TRACKER.md).
13. **Aktionen für Jasper:** Besitz und Staffeln einzeln ändern, Empfehlungen, Erinnerungen. Normale HA-Aktionen mit der Anmeldung von Home Assistant, keine eigene Schnittstelle. Beispiele stehen in der [README](../README.md#actions-for-assistants).
14. **Amazon-Käufe:** manueller Einmalimport aus „Purchases and Rentals.csv“ mit Vorschau und Bestätigung, kein automatischer Abruf. Die Datei kommt über den Upload von Home Assistant und wird sofort gelöscht, es werden keine Dateipfade gelesen. Bestellnummern werden weder gespeichert noch ausgegeben. Unklare Titel stehen nur in der Vorschau.

Erinnerungen liegen getrennt von der Bibliothek in `.storage/media_library.reminders`. Das Format der Bibliothek ist unverändert.

Bewusst weggelassen: gemeinsame Listen mehrerer Benutzer, Episoden, Wake-on-LAN fürs Schlafzimmer,
eine Suche nach Netflix-Nummern.

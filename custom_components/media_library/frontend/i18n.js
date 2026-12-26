/** The texts of the page: German in the code, English here. */
export const ENGLISH = {
  'Heute Abend': 'Tonight', 'Entdecken': 'Discover', 'Bibliothek': 'Library', 'Merkliste': 'Watchlist', 'Suche': 'Search',
  'Film & Serien': 'Movies & Series', 'Zurück': 'Back', 'Menü': 'Menu', 'Trailer schließen': 'Close trailer',
  'Filmdaten und Bilder von TMDB, Verfügbarkeit von': 'Movie data and images from TMDB, availability from',
  'Alle': 'All', 'Filme': 'Movies', 'Serien': 'Series', 'Film': 'Movie', 'Serie': 'Series', 'Art': 'Type',
  'Digital bei Amazon': 'Digital on Amazon', 'Sonstiges': 'Other', 'Besitz': 'Owned',
  'Gesehen': 'Watched', 'Ungesehen': 'Unwatched', 'Auf der Merkliste': 'On the watchlist', 'Merken': 'Add to watchlist', 'Gemerkt': 'On watchlist',
  'Weniger': 'Less', 'Mehr lesen': 'Read more', 'Mehr anzeigen': 'Show more', 'Mehr laden': 'Load more', 'Zurückblättern': 'Scroll back', 'Weiterblättern': 'Scroll forward',
  'In deinem Besitz: {0}': 'You own it: {0}', 'Derzeit bei keinem deiner Dienste': 'Not on any of your services right now',
  '{0} im Browser': '{0} in the browser', '{0} einschalten': 'Turn on {0}', '{0} wird eingeschaltet …': 'Turning on {0} …', '{0} konnte nicht eingeschaltet werden.': 'Could not turn on {0}.', '{0} öffnen': 'Open {0}', 'Öffnen auf': 'Open on',
  '{0} wird geöffnet: {1}': 'Opening {0}: {1}', '{0} konnte nicht geöffnet werden: {1}': '{0} could not be opened: {1}',
  'Speichern fehlgeschlagen.': 'Could not save.', 'Wird geladen': 'Loading', 'Wird geladen …': 'Loading …', 'Erneut versuchen': 'Try again',
  'Das konnte nicht geladen werden. Prüfe die Verbindung und den TMDB-Schlüssel.': 'This could not be loaded. Check the connection and the TMDB key.',
  'Noch keine Vorschläge. Suche einen Titel und merke ihn dir.': 'No suggestions yet. Search for a title and add it to your watchlist.',
  'Von deiner Merkliste': 'From your watchlist', 'Beliebt bei deinen Diensten': 'Popular on your services', 'Merkliste, jetzt streambar': 'Watchlist, streaming now',
  'Neu erschienen': 'New releases', 'Weil du „{0}“ gesehen hast': 'Because you watched “{0}”', 'Details': 'Details', 'Anderer Vorschlag': 'Another suggestion',
  'Filmvorschlag nicht verfügbar.': 'No suggestion available.', 'Noch kein Vorschlag für heute.': 'No suggestion for today yet.',
  'Ein Vorschlag für heute Abend': 'A suggestion for tonight', 'Titel suchen': 'Search titles', 'Filme und Serien suchen': 'Search movies and series',
  'Suche nach Filmen und Serien, auch außerhalb deiner Dienste.': 'Search for movies and series, including those not on your services.',
  'Kein Treffer passt zu diesen Filtern.': 'No result matches these filters.', 'Keine Treffer.': 'No results.', 'Kein Titel passt zu diesen Filtern.': 'No title matches these filters.',
  'Staffeln': 'Seasons', 'Staffel {0}': 'Season {0}', '{0} Folge': '{0} episode', '{0} Folgen': '{0} episodes', 'noch nicht erschienen': 'not released yet',
  '{0} · Teil {1} von {2}': '{0} · Part {1} of {2}', 'Dieser Film': 'This movie', 'Idee': 'Created by', 'Regie': 'Directed by',
  'Erstausstrahlung': 'First aired', 'Erschienen': 'Released', 'Genres': 'Genres', 'Originaltitel': 'Original title',
  'Handlung': 'Plot', 'Keine Beschreibung verfügbar.': 'No description available.', 'Besetzung': 'Cast', 'Ähnliche Titel': 'Similar titles',
  '{0} Jahre': 'aged {0}', 'Geboren': 'Born', 'Gestorben': 'Died', 'Geburtsort': 'Place of birth', 'Keine Biografie verfügbar.': 'No biography available.',
  'Filme und Serien': 'Movies and series', 'Sortierung': 'Sort by', 'Bekannteste': 'Best known', 'Neueste': 'Newest', 'Beliebteste': 'Most popular', 'Beste Bewertung': 'Best rated',
  'Filmabend': 'Movie night', '{0} konnte nicht gestartet werden.': '{0} could not be started.',
  'Tipp von {0}': 'Tip from {0}', 'Tipps von {0}': 'Tips from {0}', 'Tipp für dich': 'A tip for you', 'Tipps für dich': 'Tips for you', 'Kein Interesse': 'Not interested',
  'Keine Titel gefunden.': 'No titles found.', 'Dienste': 'Services', 'Genre': 'Genre', 'Alle Genres': 'All genres', 'Jahr': 'Year', 'Alle Jahre': 'All years', '{0}er': '{0}s',
  'Bewertung': 'Rating', 'Jede Bewertung': 'Any rating', 'ab {0}': '{0} and up', 'Nicht im Besitz': 'Not owned', 'Filter': 'Filters', 'Fertig': 'Done',
  'Hier ist nichts Neues für dich dabei.': 'Nothing new for you here.', 'Deine Merkliste ist leer.': 'Your watchlist is empty.',
  'Du hast noch nichts als gesehen markiert.': 'You have not marked anything as watched yet.', 'Du hast noch nichts als Besitz eingetragen.': 'You have not marked anything as owned yet.',
  '{0} Staffel gesehen': '{0} season watched', '{0} Staffeln gesehen': '{0} seasons watched',
  'Jetzt streambar': 'Streaming now', 'Zuletzt hinzugefügt': 'Recently added', 'Titel': 'Title',
};

let language;
/** Use the language of the user's Home Assistant profile; anything but German is shown in English. */
export const setLanguage = value => { language = value; };
const current = () => language || document.documentElement?.lang || 'en';
const german = () => current().startsWith('de');
/** For dates, numbers and sorting. */
export const locale = () => current() === 'de' ? 'de-AT' : current();
export const t = (text, ...values) => (german() ? text : ENGLISH[text] ?? text).replace(/\{(\d)\}/g, (_, i) => values[i]);

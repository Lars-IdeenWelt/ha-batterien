# Batterien für Home Assistant

Findet alle Geräte mit Batterie, erkennt Batterietyp und Anzahl und zeigt alles in einer Dashboard-Karte.

<img src="bilder/karte.png" width="260" alt="Karte mit den Kategorien Leer, Bis 50 % und Bis 100 %"> <img src="bilder/geraet_waehlen.png" width="260" alt="Auswahl des Geräts"> <img src="bilder/batterie_eintragen.png" width="260" alt="Batterietyp und Anzahl eintragen">

## Funktionen

- Sortiert Batterien nach Leer, Bis 50 % und Bis 100 %
- Erkennt Typ und Anzahl anhand von Hersteller und Modell
- Unbekannte Geräte lassen sich von Hand eintragen, auch für alle Geräte desselben Modells
- Einkaufsliste mit den Batterien, die gerade gebraucht werden

## Installation über HACS

1. In HACS dieses Repository als benutzerdefiniertes Repository vom Typ „Integration“ hinzufügen (dafür muss es öffentlich sein).
2. „Batterien“ herunterladen und Home Assistant neu starten.
3. Einstellungen > Geräte & Dienste > Integration hinzufügen > „Batterien“.

## Installation von Hand

`custom_components/batterien` in den Ordner `custom_components` neben der `configuration.yaml` kopieren, Home Assistant neu starten und die Integration hinzufügen.

## Karte

Die Karte ist eingebaut, eine Ressource muss nicht angelegt werden. Nach dem Einrichten die Seite einmal neu laden.

```yaml
type: custom:batterie-karte
title: Batterien
```

Typ, Anzahl, ausgeblendete Geräte und Grenzen stehen bei der Integration unter „Konfigurieren“.

## Datenbank

`library.json` stammt aus dem Projekt [Battery Notes](https://github.com/andrew-codechimp/HA-Battery-Notes) von Andrew Jackson (MIT-Lizenz, siehe `custom_components/batterien/library_LICENSE.txt`), Stand 25.12.2026.

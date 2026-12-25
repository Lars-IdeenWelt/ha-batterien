# <img src="custom_components/batterien/brand/icon.png" width="40" alt=""> Batterien für Home Assistant

Eine einfache Liste aller Geräte mit Batterie, dahinter Anzahl und Typ.

<img src="bilder/liste.png" width="300" alt="Liste der Geräte mit Anzahl und Batterietyp"> <img src="bilder/auswaehlen.png" width="300" alt="Geräte für die Liste auswählen"> <img src="bilder/bearbeiten.png" width="300" alt="Typ und Anzahl in der Karte ändern">

## Funktionen

- Findet alle Geräte mit Batterie-Sensor
- Erkennt Anzahl und Typ anhand von Hersteller und Modell, den Rest trägst du von Hand ein
- Über „Auswählen“ in der Karte bestimmst du, welche Geräte angezeigt werden (nur für Administratoren)
- Sensoren für Automationen: Anzahl leerer Batterien und Einkaufsliste, beide nur für ausgewählte Geräte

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

Zum Ändern in der Karte auf ein Gerät tippen, Typ und Anzahl einstellen und speichern (nur für Administratoren). Alternativ geht es bei der Integration unter „Konfigurieren“.

## Datenbank

`library.json` stammt aus dem Projekt [Battery Notes](https://github.com/andrew-codechimp/HA-Battery-Notes) von Andrew Jackson (MIT-Lizenz, siehe `custom_components/batterien/library_LICENSE.txt`), Stand 25.12.2026.

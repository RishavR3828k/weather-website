# WeatherScope – Fixed City Search & Compare

## Run the dashboard
1. Extract this ZIP into a folder.
2. Open the folder in VS Code and run it with **Live Server**, or from a terminal run `python -m http.server 8000`.
3. Open `http://localhost:8000` in your browser.
4. Keep an internet connection enabled: live conditions and geocoding use the Open-Meteo API; charts use Chart.js from jsDelivr.

## Fixes in this build
- City search validates the geocoding response and coordinates before changing the dashboard location.
- Searches up to 10 matching place results and prefers an exact city-name match.
- City-search requests time out cleanly and display a useful error when a city cannot be found.
- Missing/null weather values now display as `—` instead of misleading `0`, `null`, or `NaN` values.
- Current weather and forecast cards handle partial API responses safely.
- Two-city and multi-city comparison reject responses with no usable current readings.
- Existing two-city and multi-city comparison features and startup fixes are retained.

## Data note
Live values require the Open-Meteo service to be reachable. Historical charts may show clearly labelled demo data if the archive API is unavailable; that demo data is not live weather.

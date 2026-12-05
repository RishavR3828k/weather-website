# Project: Heavy Rainfall Risk Detection Feature Integration

Act as a Senior Python Django Full Stack Developer and Data Science Engineer.

I am developing a Weather Forecasting and Disaster Prediction Website. I want to implement a complete Heavy Rainfall Risk Detection feature and integrate it into my existing website.

## 1. Existing Technology Stack

- Backend: Python and Django
- Frontend: HTML, CSS, JavaScript, Bootstrap
- Weather API: Open-Meteo API
- Database: SQLite
- Data Processing: Python and Pandas (optional)
- Charts: Chart.js

## 2. Important: Existing Project Files

I ALREADY HAVE these frontend files:

- index.html
- style.css
- script.js

Do not create duplicate copies of these files unless absolutely necessary.

Before writing code, inspect my existing files and understand their structure.

Explain exactly where the new code should be inserted.

### Frontend integration instructions

**A. index.html**

- Add a new navigation option named "Heavy Rainfall Risk Detection".
- Add a dedicated Heavy Rainfall Risk Detection section to the existing dashboard.
- Include a location search input.
- Display rainfall measurements and risk categories.
- Add rainfall probability, risk indicator and weather alerts.
- Add a chart container for hourly rainfall visualization.
- Add a safety recommendations section.
- Reuse the existing Bootstrap layout and design.
- Do not remove or replace existing website sections.

**B. style.css**

- Add the new CSS styles at the END of the existing style.css.
- Do not delete or overwrite existing CSS.
- Create responsive dashboard cards.
- Use the following risk colors:
  - Low: Green
  - Moderate: Yellow
  - High: Orange
  - Extreme: Red
- Ensure compatibility with mobile, tablet and desktop screens.

**C. script.js**

- Add the new JavaScript functionality at the END of the existing script.js.
- Do not overwrite existing JavaScript functions.
- Use uniquely named functions to prevent naming conflicts.
- Implement API requests and dashboard updates.
- Implement the rainfall chart using Chart.js.
- Handle loading indicators, invalid locations and API errors.
- Avoid duplicate event listeners.

## 3. Django Backend Structure

Create a separate Django application named:

rainfall_detection

Create these files:

rainfall_detection/
    __init__.py
    apps.py
    services.py
    views.py
    urls.py

The frontend templates and static files should be integrated with my existing structure.

If my existing index.html is already being served by Django, reuse it rather than creating another homepage.

## 4. Weather Data Collection

Use Open-Meteo APIs.

Geocoding API:
https://geocoding-api.open-meteo.com/v1/search

Forecast API:
https://api.open-meteo.com/v1/forecast

Requirements:

- Allow users to search for any city.
- Convert city names into latitude and longitude.
- Fetch hourly precipitation data.
- Fetch hourly precipitation probability.
- Fetch date and time.
- Handle invalid locations and API failures.
- Handle missing weather measurements.

## 5. Heavy Rainfall Risk Detection Algorithm

Create a separate function inside services.py.

Function name:

calculate_rainfall_risk()

Requirements:

- Accept hourly rainfall measurements.
- Calculate cumulative rainfall over rolling 3-hour periods.
- Identify the maximum 3-hour rainfall.
- Determine the highest risk category.
- Return rainfall amount, risk category and risk score.
- Handle empty, missing and invalid data.

Use these configurable example thresholds:

| Rainfall in 3 hours | Risk |
| Below 7.5 mm | Low |
| 7.5–24.9 mm | Moderate |
| 25–49.9 mm | High |
| 50 mm or above | Extreme |

Risk scores:
- Low = 1
- Moderate = 2
- High = 3
- Extreme = 4

Do not treat missing rainfall values as zero.

## 6. Dashboard Requirements

Display:

1. Current searched location.
2. Expected rainfall.
3. Maximum 3-hour cumulative rainfall.
4. Rainfall probability.
5. Risk category.
6. Risk score.
7. Hourly rainfall chart.
8. Weather alert notifications.
9. Safety recommendations.

Generate recommendations according to the detected risk level.

## 7. Backend and Frontend Communication

Use Django views to communicate with the Open-Meteo API and process rainfall data.

Create a JSON endpoint for the frontend.

Use JavaScript fetch() to request data from Django.

The data flow must be:

User searches city
→ JavaScript sends request to Django
→ Django fetches coordinates
→ Django requests Open-Meteo forecast
→ services.py calculates rainfall risk
→ Django returns JSON
→ JavaScript updates dashboard and chart.

Do not expose API processing logic unnecessarily in frontend JavaScript.

## 8. URL Integration

Create rainfall_detection/urls.py.

Provide instructions for adding the following route to my existing main project's urls.py:

path('rainfall-risk/', include('rainfall_detection.urls'))

Also explain how to register the new application in INSTALLED_APPS.

Avoid duplicate URL names and conflicting routes.

## 9. Important Integration Rules

- Never replace my existing index.html.
- Never replace my existing style.css.
- Never replace my existing script.js.
- Never remove existing weather forecasting features.
- Never create duplicate IDs.
- Never create duplicate JavaScript functions.
- Preserve the existing navbar and website layout.
- Reuse existing base.html if available.
- Follow my existing Django project structure.
- Add only the necessary code.
- Use comments to identify newly added code.
- Do not assume that my project has a particular app name.

## 10. Expected Final Output

When a user searches for a city:

1. Fetch weather forecast data.
2. Calculate rolling 3-hour rainfall.
3. Detect heavy rainfall risk.
4. Classify risk as Low, Moderate, High or Extreme.
5. Display rainfall measurements.
6. Display the rainfall chart.
7. Generate weather alerts.
8. Display safety recommendations.

## 11. Code Generation Instructions

Before generating code:

First ask me to provide my existing:
- index.html
- style.css
- script.js
- Django settings.py
- Main urls.py
- Existing views.py

After inspecting my files:

1. Explain the integration architecture.
2. Provide complete code for each new backend file.
3. Show the exact code to add to index.html.
4. Show the exact CSS to append to style.css.
5. Show the exact JavaScript to append to script.js.
6. Explain where each code block must be pasted.
7. Explain all URL and application registrations.
8. Explain how to run migrations if needed.
9. Provide testing instructions.
10. Explain how to troubleshoot common errors.

Provide actual executable code, not pseudocode.

My main objective is to integrate Heavy Rainfall Risk Detection into my existing Weather Forecasting and Disaster Prediction Website without breaking any existing features.
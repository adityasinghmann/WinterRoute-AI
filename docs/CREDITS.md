# Credits, licences and AI tools

## AI tools used
- **Claude Code (Anthropic, Claude Opus 5.5)**: generated the initial engine, Lambda handlers, SAM template, React dashboard, tests and docs from the project brief. All code was reviewed and is maintained by the team.
- **Amazon Bedrock** (runtime): writes the plain-language explanation of each recommendation from engine output.
- Original project idea/brief was drafted with the help of ChatGPT (as referenced in the brief). _Edit this list to match what you actually used._

## Data sources
| Source | Use | Licence / terms |
|---|---|---|
| [Open-Meteo](https://open-meteo.com) Forecast API | visibility, temperature, humidity, wind, precipitation | Data CC BY 4.0; free API for non-commercial use |
| Open-Meteo Air Quality API (CAMS) | PM2.5, PM10, US AQI | CC BY 4.0 (Copernicus/CAMS attribution) |
| Open-Meteo Geocoding API (GeoNames) | place search | CC BY 4.0 |
| [OSRM](https://project-osrm.org) public demo server | route alternatives | OSRM code BSD-2-Clause; demo server fair-use policy; road data © OpenStreetMap contributors (ODbL) |
| OpenStreetMap tiles | map background | © OpenStreetMap contributors, ODbL; tile usage policy applies |

## Third-party software
| Package | Version | Licence |
|---|---|---|
| react, react-dom | 18.3.1 | MIT |
| leaflet | 1.9.4 | BSD-2-Clause |
| vite | 5.4.x | MIT |
| @vitejs/plugin-react | 4.x | MIT |
| boto3 (AWS Lambda runtime, not bundled) | runtime | Apache-2.0 |

`react-leaflet` was deliberately not used (Hippocratic-2.1 licence); the map is a
small wrapper around plain Leaflet.

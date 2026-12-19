# Risk & optimisation model

## 1. Route segmentation
Each OSRM route (up to 3 alternatives) is split into ~8 km segments. Each segment
midpoint is snapped to a 0.1° grid cell (~11 km) so nearby segments share one
forecast and the DynamoDB cache stays small.

## 2. Time-dependent traversal
For a departure time `t0`, segment *i* is evaluated at the time the vehicle is
expected to enter it. Forecast values are linearly interpolated between hourly
steps. Segment speed is `min(route speed, profile vmax, safe speed)`, and the
resulting segment time pushes every later segment forward, so fog early in a trip
changes which forecast hour you meet later.

### Visibility safe speed
Largest `v` with `v·t_r + v²/(2a) ≤ d`, where `d` = half the reported visibility
(time to perceive and identify a hazard), `t_r` = 2.0 s reaction time,
`a` = 4.5 m/s² (2.0 m/s² when ice is likely). Example: 65 m visibility → ~35 km/h.

## 3. Hazards (0..1)
| Hazard | Formula |
|---|---|
| Fog | log-scale between 2 km (0) and 40 m (1) visibility |
| Ice / frost | `clamp((2 − T)/4)` × moisture (RH > 75% or precipitation) |
| Air quality | `clamp((US AQI − 100)/300)` |
| Wind chill | `clamp((8 − wind chill)/18)`, riding speed added for two-wheelers |
| Rain | `clamp(mm/h / 5)` |

Segment risk = `100 × (1 − Π(1 − w_k·h_k))` with weights per vehicle profile
(car, two-wheeler, bus) in `risk.py`. Two-wheelers weigh air quality and cold far
more than cars.

## 4. Trip score
`risk = 0.65 × time-weighted mean segment risk + 0.35 × worst segment risk`.
The worst-stretch term stops a short, very foggy section from being averaged away.

## 5. Uncertainty band
Each segment is re-evaluated with visibility divided and multiplied by a factor
that grows with forecast lead time (`1.4 + 0.03·lead_h`, max 2.5), giving the
pessimistic/optimistic risk range shown on the cards.

## 6. Objective and constraints
Candidate departures every 15 min from *earliest* to *deadline − fastest trip − buffer*.
Options that do not arrive `buffer` (10 min) before the deadline are infeasible.

`J = w_r·risk + w_t·(% slower than fastest base trip) + w_i·idle-wait penalty + 3·|hours from usual departure|`

The last term keeps your usual routine on calm days, when risk is flat.

| Preference | w_r | w_t | w_i |
|---|---|---|---|
| Cautious | 1.0 | 0.25 | 0.10 |
| Balanced | 0.75 | 0.5 | 0.15 |
| Fastest | 0.45 | 0.9 | 0.20 |

The feasible option with the lowest `J` is recommended; the (risk, travel time)
Pareto front is returned too. If nothing is feasible, the least-bad option is
returned with a warning.

All weights are hand-tuned assumptions for a prototype, not fitted to crash data.

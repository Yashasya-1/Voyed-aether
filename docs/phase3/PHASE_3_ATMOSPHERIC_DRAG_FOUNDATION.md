# Phase 3 — Atmospheric Drag Foundation (AETHER-DRAG-001 v0.1.0)

Code: `engines/aether_engines/orbital_mechanics/drag.py`. Tests: drag section of `engines/tests/test_phase3_engines.py`. Demonstration E.

## 1. Physics

| Quantity | Expression | Units |
|---|---|---|
| Drag force | F = ½ ρ C_d A v_rel² | kg m⁻³ · 1 · m² · m² s⁻² = kg m s⁻² = **N** |
| Ballistic coefficient (this convention) | B = m / (C_d A) | kg m⁻² |
| Drag acceleration | a = F/m = ½ ρ v_rel² / B | m s⁻² |
| Relative velocity (co-rotating atmosphere) | v_rel = v − ω⊕ ẑ × r, with ω⊕ = 7.292115 × 10⁻⁵ rad s⁻¹ | m s⁻¹ |
| Power dissipated, orbital energy loss | Ė = −F · \|v_rel\| | W |
| Circular-orbit decay (King-Hele) | da/dt = −ρ (C_d A/m) √(μ a); Δa per revolution = −2π ρ (C_d A/m) a²; dP/dt = (3/2)(P/a) da/dt | m s⁻¹, m, s s⁻¹ |

Co-rotation lowers v_rel by about 0.49 km/s at the equator at 400 km for a prograde equatorial orbit. In the orbit-averaged estimate in EXP-S01, it enters projected by cos i.

## 2. Density options (every result names the one used)

1. **User value**, with provenance.
2. **NRLMSIS 2.0** with explicit F10.7, F10.7a and Ap: observed (GFZ) or a labelled scenario.
3. **Static exponential reference**: Vallado (2013) Table 8-4. It has no solar or geomagnetic dependence and is labelled as such. It is useful only as a reference point.

At 400 km, NRLMSIS 2.0 (equinox, 12 UT, 0°/0°) gives these densities:

| Conditions | Density (kg m⁻³) |
|---|---|
| Solar minimum, quiet (F10.7 = 70, Ap = 4) | 4.2 × 10⁻¹³ |
| Moderate (150 / 15) | 3.1 × 10⁻¹² |
| Solar maximum, quiet (220 / 7) | 6.5 × 10⁻¹² |
| Solar maximum, severe storm (220 / 200) | 1.3 × 10⁻¹¹ |

The storm case is about **19–30×** the quiet solar-minimum case (Demonstration E reports ×19.2 for its settings). The exponential reference gives 3.7 × 10⁻¹².

## 3. Sensitivity and uncertainty

- **Elasticities.** ∂ln F/∂ln x = 1 for ρ, C_d and A; 2 for v_rel; 0 for m. For acceleration, m has −1. Each is verified by a one-at-a-time perturbation table: ρ × 2 → F × 2; v × 1.2 → F × 1.44; m × 1.2 → a / 1.2.
- **First-order propagation.** (σ_a/a)² = Σ (e_i σ_i)², with independent inputs. Example: σρ 30 %, σCd 10 %, σv 1 % gives √(0.09 + 0.01 + 0.0004) = 31.7 %.
- **Caveat.** For density uncertainties of tens of percent the distribution is skewed (log-normal-like), so the linear estimate understates the tails. Every result carries this note.
- **Dominant terms.** Density (solar and geomagnetic variability) and C_d × A (attitude, surface accommodation) dominate. A C_d of 2.2 is a common free-molecular assumption. When used, it must be recorded as an engineering assumption.

## 4. Numerical reference tests

| Test | Expected |
|---|---|
| ½ · 3×10⁻¹² · 2.2 · 1000 · 7660² | 0.19362948 N (rel 1e-12) |
| Dimensional bookkeeping | force exponents (kg 1, m 1, s −2) = N |
| Co-rotation magnitude | ω⊕ (R⊕ + 400 km) to 1e-12 relative |
| King-Hele da/dt | closed form, rel 1e-12; negative sign |
| Exponential table nodes | 400 km → 3.725 × 10⁻¹², 0 km → 1.225 |
| Input validation | negative values, C_d outside 0.5–5, v > 12 km/s, ρ above sea level → rejected |

## 5. What this is not

The model assumes constant density along the window (median used), constant attitude and area, a circular-orbit approximation, and neglects winds and lift. It is **not** an orbital-decay or re-entry prediction. Full orbital environment forecasting is Phase 5.

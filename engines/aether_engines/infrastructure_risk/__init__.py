"""Infrastructure risk engine — NOT IMPLEMENTED (planned for Phase 6).

Design constraints (binding for the implementation):
* Risk = f(hazard, exposure, vulnerability, consequence) as an ORDINAL index
  with a documented interpretation; never presented as a calibrated probability
  unless a calibration study (Brier score, reliability diagram) supports it.
* The engine must return `insufficient_information` when any required input is
  missing, listing what is missing.
* All recommendations are advisory pending review by qualified professionals.
See docs/risk-methodology.md.
"""
STATUS = "planned"

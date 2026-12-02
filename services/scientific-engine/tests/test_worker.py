import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worker import HandlerResult, process_one

OMM = {"OBJECT_NAME": "TEST", "OBJECT_ID": "1998-067A", "EPOCH": "2024-01-01T12:00:00", "MEAN_MOTION": 15.5,
       "ECCENTRICITY": 0.0007, "INCLINATION": 51.64, "RA_OF_ASC_NODE": 247.46, "ARG_OF_PERICENTER": 130.5,
       "MEAN_ANOMALY": 325.0, "EPHEMERIS_TYPE": 0, "CLASSIFICATION_TYPE": "U", "NORAD_CAT_ID": 25544,
       "ELEMENT_SET_NO": 999, "REV_AT_EPOCH": 1, "BSTAR": 0.0003, "MEAN_MOTION_DOT": 0.0001, "MEAN_MOTION_DDOT": 0}


class FakeStore:
    def __init__(self, jobs):
        self.jobs, self.done, self.failed = list(jobs), [], []

    def claim(self, worker_id):
        return self.jobs.pop(0) if self.jobs else None

    def complete(self, job, out: HandlerResult):
        self.done.append((job["id"], out))

    def fail(self, job, error):
        self.failed.append((job["id"], error))


def test_empty_queue():
    assert process_one(FakeStore([]), "w") is None


def test_orbital_job_completes_with_derived_class():
    s = FakeStore([{"id": "j1", "job_type": "orbital.propagate", "organisation_id": "o",
                    "input_parameters": {"omm": OMM, "start": "2024-01-01T12:00:00+00:00", "minutes": 10, "step_s": 60}}])
    assert process_one(s, "w") == "completed"
    out = s.done[0][1]
    assert out.data_class == "derived" and len(out.result["samples"]) == 11 and out.limitations


def test_unknown_job_type_fails_cleanly():
    s = FakeStore([{"id": "j2", "job_type": "magic.predict", "organisation_id": "o"}])
    assert process_one(s, "w") == "failed" and "no handler" in s.failed[0][1]["message"]


def test_invalid_parameters_fail_not_fabricate():
    s = FakeStore([{"id": "j3", "job_type": "orbital.propagate", "organisation_id": "o", "input_parameters": {}}])
    assert process_one(s, "w") == "failed" and not s.done

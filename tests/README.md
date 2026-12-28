# Verification strategy

Run `python -m unittest discover -s tests -v` from the repository root. The suite uses only the standard library and temporary synthetic fixtures.

| File | Regression coverage |
| --- | --- |
| `test_contract.py` | CSV shape, timestamp normalization, field limits, collisions and safe errors |
| `test_features.py` | Same-time arrivals, isolated histories, rolling boundaries and label embargoes |
| `test_pipeline.py` | Split joins, checksums, input order independence, failed exports and CLI validation |
| `test_demo.py` | Seeded generation, counts, missing targets and accidental overwrite prevention |
| `test_sparkov.py` | Quarter boundaries, aliases, source labels, exact cents and provenance |

Later phases should cover stale graph projections, unauthorized case access, evidence attribution and reconnects. Never use live customer records or provider credentials in fixtures.

import io
import unittest

from data_engineering.contract import COLUMNS, DataError, read_batch, timestamp, utc_text

HEADER = ",".join(COLUMNS) + "\n"
ROW = "1,tenant,a,acct,b,d,2026-01-01T00:00:00Z,2026-01-01T00:01:00Z,750,INR,0,2026-01-02T00:00:00Z\n"


class ContractTests(unittest.TestCase):
    def test_duplicate_after_normalization(self):
        alternate = ROW.replace("00:00:00Z", "05:30:00+05:30")
        batch = read_batch(io.StringIO(HEADER + ROW + alternate))
        self.assertEqual((len(batch.events), batch.duplicates), (1, 1))
        self.assertEqual(batch.events[0].label, 0)
        self.assertEqual(utc_text(batch.events[0].event_time), "2026-01-01T00:00:00Z")

    def test_conflict_and_tenant_isolation(self):
        with self.assertRaisesRegex(DataError, "line 3: conflicting"):
            read_batch(io.StringIO(HEADER + ROW + ROW.replace("750", "751")))
        batch = read_batch(io.StringIO(HEADER + ROW + ROW.replace("tenant", "other")))
        self.assertEqual(len(batch.events), 2)

    def test_missing_optional_fields(self):
        row = ROW.replace(",d,", ",,").replace("0,2026-01-02T00:00:00Z", ",")
        event = read_batch(io.StringIO(HEADER + row)).events[0]
        self.assertIsNone(event.label)
        self.assertEqual(event.device_id, "")

    def test_reject_bad_values_without_echoing_input(self):
        for field, bad in {
            "amount_minor": ["0", "-1", "1.23", "1e2", "9" * 19],
            "currency": ["inr", "US"], "schema_version": ["2"],
            "account_id": ["", "private@example.com", "=formula"],
            "label": ["", "2"], "label_available_at": ["", "2025-01-01T00:00:00Z"],
            "event_time": ["2026-01-01T00:02:00Z", "2026-01-01T00:00:00"],
        }.items():
            for value in bad:
                with self.subTest(field=field, value=value):
                    row = ROW.strip().split(",")
                    row[COLUMNS.index(field)] = value
                    with self.assertRaises(DataError) as caught:
                        read_batch(io.StringIO(HEADER + ",".join(row)))
                    self.assertNotIn("private@", str(caught.exception))

    def test_reject_invalid_timestamps(self):
        for suffix in ("+05:60", "+24:00", "-00:00", ".001Z"):
            with self.assertRaises(DataError):
                timestamp("2026-01-01T00:00:00" + suffix)

    def test_invalid_files(self):
        for text in ("", HEADER, HEADER + "\n", HEADER + ROW.rstrip() + ",",
                     HEADER.replace("tenant_id", "event_id") + ROW, HEADER + '"'):
            with self.assertRaises(DataError):
                read_batch(io.StringIO(text))

"""Disposable PostgreSQL integration tests; no real participant records."""
import os
import tempfile
import unittest
import uuid

from backend.postgres_sync import PostgresSync, SyncRejected
from backend.store import Store

DSN = os.environ.get("DRIVE_SENTINEL_TEST_POSTGRES_DSN")


@unittest.skipUnless(DSN, "Requires a disposable PostgreSQL test database")
class PostgresIntegrationTests(unittest.TestCase):
    def setUp(self):
        import psycopg
        from psycopg import sql
        self.psycopg = psycopg
        self.sql = sql
        self.schema = "ds_test_" + uuid.uuid4().hex
        with psycopg.connect(DSN) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
        self.addCleanup(self.drop_schema)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(self.temp.name)
        self.addCleanup(self.store.db.close)
        self.sync = PostgresSync(DSN, connect=lambda _: self.connection())

    def connection(self):
        return self.psycopg.connect(DSN, options="-c search_path=" + self.schema)

    def drop_schema(self):
        with self.psycopg.connect(DSN) as conn:
            conn.execute(self.sql.SQL("DROP SCHEMA {} CASCADE").format(self.sql.Identifier(self.schema)))

    def signed_report(self):
        session = self.store.transition("start")["session"]["id"]
        self.store.transition("end")
        report = self.store.report(session)
        self.assertTrue(report["integrity"]["valid"])
        self.assertTrue(report["integrity"]["signature_valid"])
        return report

    def test_signed_report_retries_and_conflicting_replica(self):
        report = self.signed_report()
        count = len(report["events"])
        self.assertGreater(count, 0)
        for _ in range(2):
            self.assertEqual(self.sync.sync_report(report)["events"], count)
        with self.connection() as conn:
            rows = conn.execute("SELECT body, hash FROM drive_sentinel_events ORDER BY seq").fetchall()
            self.assertEqual(rows, [(event, event["hash"]) for event in report["events"]])
            conn.execute("UPDATE drive_sentinel_events SET body = '{}'::jsonb WHERE seq = %s", (report["events"][-1]["seq"],))
            # Remove earlier events to check that a later conflict rolls back new inserts.
            conn.execute("DELETE FROM drive_sentinel_events WHERE seq <> %s", (report["events"][-1]["seq"],))
        with self.assertRaises(SyncRejected):
            self.sync.sync_report(report)
        with self.connection() as conn:
            self.assertEqual(conn.execute("SELECT body FROM drive_sentinel_events").fetchall(), [({},)])

    def test_running_report_is_rejected_without_replica_table(self):
        session = self.store.transition("start")["session"]["id"]
        with self.assertRaises(SyncRejected):
            self.sync.sync_report(self.store.report(session))
        with self.connection() as conn:
            self.assertIsNone(conn.execute("SELECT to_regclass('drive_sentinel_events')").fetchone()[0])


if __name__ == "__main__":
    unittest.main()

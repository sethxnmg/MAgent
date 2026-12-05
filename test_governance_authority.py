import unittest

from magent.authority import AuthorityGate
from magent.governance import AuditTrail, VersionedRecord


class VersionedRecordTests(unittest.TestCase):
    def test_versions_preserve_history_and_copy_caller_data(self) -> None:
        record = VersionedRecord("finding-1")
        first_data = {"claim": "initial", "sources": ["source-a"]}
        self.assertEqual(record.add_version(first_data, "reviewer-1"), 1)
        first_data["sources"].append("caller-mutation")

        self.assertEqual(
            record.add_version({"claim": "revised"}, "reviewer-2"), 2
        )
        self.assertEqual(
            record.history(),
            [
                {
                    "version": 1,
                    "data": {"claim": "initial", "sources": ["source-a"]},
                    "actor": "reviewer-1",
                    "timestamp": record.history()[0]["timestamp"],
                },
                {
                    "version": 2,
                    "data": {"claim": "revised"},
                    "actor": "reviewer-2",
                    "timestamp": record.history()[1]["timestamp"],
                },
            ],
        )

    def test_invalid_key_actor_or_data_does_not_append_version(self) -> None:
        invalid_records = [
            (VersionedRecord(""), {"value": 1}, "reviewer"),
            (VersionedRecord("record"), {"value": 1}, " "),
            (VersionedRecord("record"), ["not", "a", "mapping"], "reviewer"),
        ]
        for record, data, actor in invalid_records:
            with self.subTest(key=record.key, actor=actor, data=data):
                with self.assertRaises((TypeError, ValueError)):
                    record.add_version(data, actor)
                self.assertEqual(record.current_version, 0)
                self.assertEqual(record.history(), [])

    def test_audit_trail_version_record_preserves_prior_versions(self) -> None:
        audit = AuditTrail()
        self.assertEqual(audit.version_record("item", {"v": 1}, "human"), 1)
        self.assertEqual(audit.version_record("item", {"v": 2}, "human"), 2)
        self.assertEqual(
            [entry["data"] for entry in audit.record_history("item")],
            [{"v": 1}, {"v": 2}],
        )


class AuthorityGateCopyTests(unittest.TestCase):
    def test_returned_dictionaries_cannot_mutate_stored_records(self) -> None:
        gate = AuthorityGate()
        proposed = gate.propose_conclusion(
            "conclusion-1",
            "hypothesis-1",
            "Review pending.",
            metadata={"nested": {"labels": ["original"]}},
        )
        proposed_dict = proposed.to_dict()
        proposed_dict["metadata"]["nested"]["labels"].append("changed")

        stored = gate.get_conclusion("conclusion-1")
        self.assertEqual(stored.metadata, {"nested": {"labels": ["original"]}})
        self.assertEqual(
            stored.to_dict()["metadata"]["nested"]["labels"], ["original"]
        )

        blocked = gate.block_autonomous_action("release", "human decision required")
        blocked["reason"] = "changed"
        self.assertEqual(
            gate.list_blocked_actions()[0]["reason"], "human decision required"
        )


if __name__ == "__main__":
    unittest.main()

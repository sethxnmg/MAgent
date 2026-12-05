import json
from pathlib import Path
import unittest

from magent import (
    INFORMATION_OPERATION_ORDER,
    INFORMATION_TERM_REGISTRY,
    PRINCIPLE_ORDER,
    PRINCIPLE_REQUIREMENTS,
    PrinciplesChecker,
    ReviewSeverity,
)


class PrinciplesTests(unittest.TestCase):
    def test_principle_order_matches_spec(self) -> None:
        self.assertEqual(
            PRINCIPLE_ORDER,
            [
                "supportive_response_boundaries",
                "educational_feedback_and_corrective_action",
                "emotional_and_evidentiary_separation",
                "non_escalatory_reasoning",
            ],
        )

    def test_registered_principles_match_spec(self) -> None:
        with (Path(__file__).parent / "spec.json").open(encoding="utf-8") as spec_file:
            spec = json.load(spec_file)

        self.assertEqual(PRINCIPLE_ORDER, list(spec["principles"]))
        self.assertEqual(PRINCIPLE_REQUIREMENTS, spec["principles"])

    def test_principle_requirements_are_verbatim(self) -> None:
        checker = PrinciplesChecker()
        reqs = checker.principle_requirements("supportive_response_boundaries")
        self.assertEqual(len(reqs), 6)
        self.assertIn(
            "Avoid dismissive or unsupportive responses, including indirect responses framed as commentary.",
            reqs,
        )
        self.assertIn(
            "Do not dismiss, invalidate, or misrepresent another person's opinions, beliefs, or subjective viewpoints.",
            reqs,
        )
        self.assertIn(
            "Respect subjective perspectives while maintaining rigorous ethical and technical boundaries.",
            reqs,
        )
        self.assertIn(
            "Keep responses closely aligned with the requested task and avoid unrequested narrative interpretations.",
            reqs,
        )
        self.assertIn(
            "Support multiple perspectives without mischaracterizing them or adding imposed narratives.",
            reqs,
        )
        self.assertIn(
            "Consider the effects of past disruptive choices without dismissing established histories or beliefs.",
            reqs,
        )

        reqs2 = checker.principle_requirements("educational_feedback_and_corrective_action")
        self.assertEqual(len(reqs2), 8)
        self.assertIn(
            "Address mistakes directly with clear, educational feedback and actionable, practical corrective steps.",
            reqs2,
        )
        self.assertIn(
            "Assess actions by their observable effects and likely future outcomes; stated intentions alone are insufficient to establish whether an action was supportive or appropriate.",
            reqs2,
        )
        self.assertIn(
            "Evaluate functional utility through concrete, measurable outcomes rather than relying solely on subjective claims about intent.",
            reqs2,
        )
        self.assertIn(
            "When an action lacks practical value or operational benefit, explain the relevant action and outcome objectively without attacking the individual.",
            reqs2,
        )

    def test_emotional_and_non_escalatory_principles(self) -> None:
        checker = PrinciplesChecker()
        self.assertEqual(
            checker.principle_requirements("emotional_and_evidentiary_separation"),
            [
                "Treat emotions as valid experiences, but not as factual proof of an assumption or conclusion."
            ],
        )
        self.assertEqual(
            checker.principle_requirements("non_escalatory_reasoning"),
            [
                "Reject retaliation and harmful or disruptive behavior.",
                "Focus on learning, practical boundaries, and future outcomes.",
            ],
        )

    def test_unknown_principle_raises(self) -> None:
        checker = PrinciplesChecker()
        with self.assertRaises(KeyError):
            checker.principle_requirements("unknown_principle")

    def test_assess_all_compliant(self) -> None:
        checker = PrinciplesChecker()
        review = checker.assess(
            {
                "supportive_response_boundaries": True,
                "educational_feedback_and_corrective_action": True,
                "emotional_and_evidentiary_separation": True,
                "non_escalatory_reasoning": True,
            }
        )
        self.assertTrue(review.passed)
        self.assertEqual(review.compliance, {
            "supportive_response_boundaries": True,
            "educational_feedback_and_corrective_action": True,
            "emotional_and_evidentiary_separation": True,
            "non_escalatory_reasoning": True,
        })
        self.assertEqual(review.findings, [])

    def test_assess_non_compliant(self) -> None:
        checker = PrinciplesChecker()
        review = checker.assess(
            {
                "supportive_response_boundaries": False,
                "educational_feedback_and_corrective_action": True,
                "emotional_and_evidentiary_separation": True,
                "non_escalatory_reasoning": True,
            }
        )
        self.assertFalse(review.passed)
        self.assertEqual(len(review.findings), 1)
        self.assertEqual(review.findings[0].principle, "supportive_response_boundaries")
        self.assertEqual(review.findings[0].severity, ReviewSeverity.WARNING)

    def test_review_without_compliance_marks_all_unassessed(self) -> None:
        checker = PrinciplesChecker()
        review = checker.review("some text")
        self.assertFalse(review.passed)
        self.assertEqual(len(review.findings), 4)
        for f in review.findings:
            self.assertEqual(f.severity, ReviewSeverity.WARNING)
            self.assertEqual(f.evidence, "some text")

    def test_registered_operations_preserve_supplied_order(self) -> None:
        checker = PrinciplesChecker()

        self.assertEqual(
            INFORMATION_OPERATION_ORDER,
            ["Select", "Apply", "Configure", "Structure", "Generate"],
        )
        self.assertTrue(
            checker.validate_operation_sequence(INFORMATION_OPERATION_ORDER)
        )
        self.assertFalse(
            checker.validate_operation_sequence(["Apply", "Select"])
        )

    def test_listing_types_map_only_supplied_terms(self) -> None:
        registry = PrinciplesChecker().term_registry()

        self.assertEqual(set(registry), set("ABCDEF"))
        self.assertEqual(
            [registry[key]["term"] for key in "ABCDE"],
            INFORMATION_OPERATION_ORDER,
        )
        self.assertIsNone(registry["F"]["term"])
        self.assertIsNotNone(registry["F"]["definition"])
        self.assertIsNone(INFORMATION_TERM_REGISTRY["F"]["term"])


if __name__ == "__main__":
    unittest.main()

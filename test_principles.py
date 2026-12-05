import unittest

from magent import (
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
            "Write complex topics for beginners and educators as clear, simple, ethical, and actionable steps.",
            reqs2,
        )

        reqs3 = checker.principle_requirements("emotional_and_evidentiary_separation")
        self.assertEqual(len(reqs3), 1)
        self.assertIn(
            "Treat emotions as valid experiences, but not as factual proof of an assumption or conclusion.",
            reqs3,
        )

        reqs4 = checker.principle_requirements("non_escalatory_reasoning")
        self.assertEqual(len(reqs4), 2)
        self.assertIn(
            "Reject retaliation and harmful or disruptive behavior.",
            reqs4,
        )
        self.assertIn(
            "Focus on learning, practical boundaries, and future outcomes.",
            reqs4,
        )

    def test_unknown_principle_raises(self) -> None:
        checker = PrinciplesChecker()
        with self.assertRaises(KeyError):
            checker.principle_requirements("nonexistent_principle")

    def test_all_four_principles_are_known(self) -> None:
        checker = PrinciplesChecker()
        for name in PRINCIPLE_ORDER:
            # Should not raise; each returns a non-empty list.
            requirements = checker.principle_requirements(name)
            self.assertGreater(len(requirements), 0)

    def test_assess_all_compliant(self) -> None:
        checker = PrinciplesChecker()
        compliance = {name: True for name in PRINCIPLE_ORDER}
        review = checker.assess(compliance)
        self.assertTrue(review.passed)
        self.assertEqual(review.compliance, compliance)
        self.assertEqual(review.findings, [])

    def test_assess_one_non_compliant(self) -> None:
        checker = PrinciplesChecker()
        compliance = {name: True for name in PRINCIPLE_ORDER}
        compliance["non_escalatory_reasoning"] = False
        review = checker.assess(compliance)
        self.assertFalse(review.passed)
        self.assertEqual(len(review.findings), 1)
        self.assertEqual(review.findings[0].principle, "non_escalatory_reasoning")
        self.assertEqual(review.findings[0].severity, ReviewSeverity.WARNING)
        self.assertFalse(review.compliance["non_escalatory_reasoning"])

    def test_review_without_compliance_marks_all_unassessed(self) -> None:
        checker = PrinciplesChecker()
        review = checker.review("some text")
        self.assertFalse(review.passed)
        self.assertEqual(len(review.findings), len(PRINCIPLE_ORDER))
        for f in review.findings:
            self.assertEqual(f.severity, ReviewSeverity.WARNING)
            self.assertEqual(f.evidence, "some text")


if __name__ == "__main__":
    unittest.main()

import unittest

from app.analysis import analyze_profile, validate_instagram_username


class UsernameValidationTests(unittest.TestCase):
    def test_accepts_instagram_username_characters_and_optional_at(self) -> None:
        self.assertEqual(validate_instagram_username(" @_sg.2025 "), "_sg.2025")

    def test_accepts_maximum_username_length(self) -> None:
        username = "a" * 30
        self.assertEqual(validate_instagram_username(username), username)

    def test_rejects_invalid_username_format_or_length(self) -> None:
        invalid_usernames = ["", "name with spaces", "bad!name", "a" * 31, "name/"]
        for username in invalid_usernames:
            with self.subTest(username=username):
                with self.assertRaises(ValueError):
                    validate_instagram_username(username)


class ProfileAnalysisTests(unittest.TestCase):
    def test_missing_comparison_information_adds_no_points(self) -> None:
        result = analyze_profile("suspected.account")

        self.assertEqual(result["risk_score"], 0)
        self.assertEqual(result["risk_level"], "Low")
        self.assertEqual(result["indicators"], [])
        self.assertEqual(result["comparison_fields"], [])
        self.assertIn("could not be assessed", result["assessment_note"])

    def test_single_username_indicator_cannot_be_high_risk(self) -> None:
        result = analyze_profile(
            suspected_username="brand.support",
            original_username="brandsupport",
        )

        self.assertEqual(result["risk_score"], 50)
        self.assertEqual(result["risk_level"], "Medium")
        self.assertEqual(len(result["indicators"]), 1)

    def test_single_display_name_or_bio_indicator_cannot_be_high_risk(self) -> None:
        display_name_result = analyze_profile(
            suspected_username="suspected.account",
            suspected_display_name="Brand Support",
            original_display_name="Brand Support",
        )
        bio_result = analyze_profile(
            suspected_username="suspected.account",
            suspected_bio="Official support account",
            original_bio="Official support account",
        )

        self.assertEqual(display_name_result["risk_level"], "Medium")
        self.assertEqual(bio_result["risk_level"], "Medium")
        self.assertEqual(len(display_name_result["indicators"]), 1)
        self.assertEqual(len(bio_result["indicators"]), 1)

    def test_multiple_indicators_explain_the_entire_high_score(self) -> None:
        result = analyze_profile(
            suspected_username="brand.support",
            original_username="brandsupport",
            suspected_display_name="Brand Support",
            original_display_name="Brand Support",
        )

        self.assertEqual(result["risk_score"], 75)
        self.assertEqual(result["risk_level"], "High")
        self.assertEqual(
            sum(indicator["points"] for indicator in result["indicators"]),
            result["risk_score"],
        )
        self.assertEqual(
            {indicator["code"] for indicator in result["indicators"]},
            {"username_similarity", "display_name_similarity"},
        )
        self.assertTrue(all(indicator["reason"] for indicator in result["indicators"]))

    def test_display_name_and_bio_are_compared_only_when_both_are_present(self) -> None:
        result = analyze_profile(
            suspected_username="different.account",
            suspected_display_name="Original Name",
            original_display_name="Original Name",
            suspected_bio="Official profile",
        )

        self.assertEqual(result["risk_score"], 25)
        self.assertEqual(result["comparison_fields"], ["display_name"])
        self.assertEqual(
            [indicator["code"] for indicator in result["indicators"]],
            ["display_name_similarity"],
        )

    def test_recommendations_do_not_claim_live_data_access(self) -> None:
        result = analyze_profile("example.account")

        self.assertTrue(result["recommendations"])
        self.assertIn("not a live Instagram lookup", result["assessment_note"])


if __name__ == "__main__":
    unittest.main()

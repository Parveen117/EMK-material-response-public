from dataclasses import replace
import math
import tempfile
import unittest
from pathlib import Path

from src.emk_lambda_material_response_v1 import (
    MaterialState,
    demo_materials,
    evaluate_material,
    run_demo,
)


class MaterialResponseTests(unittest.TestCase):
    def test_demo_is_deterministic(self) -> None:
        first = [evaluate_material(item) for item in demo_materials()]
        second = [evaluate_material(item) for item in demo_materials()]
        self.assertEqual(first, second)

    def test_reciprocity_gap_matches_matrix_difference(self) -> None:
        response = evaluate_material(demo_materials()[0])
        expected = abs(response.onsager_matrix.L_qe - response.onsager_matrix.L_eq)
        self.assertAlmostEqual(response.reciprocity_gap, expected)

    def test_stability_score_is_bounded(self) -> None:
        for material in demo_materials():
            response = evaluate_material(material)
            self.assertGreaterEqual(response.stability_score, 0.0)
            self.assertLessEqual(response.stability_score, 1.0)

    def test_invalid_fractional_descriptor_is_rejected(self) -> None:
        invalid = MaterialState(
            "invalid",
            300,
            0.0,
            0.0,
            0.0,
            1.2,
            0.2,
            0.2,
            0.2,
        )
        with self.assertRaises(ValueError):
            evaluate_material(invalid)

    def test_fractional_descriptor_bounds(self) -> None:
        base = demo_materials()[0]
        fields = ("defect_density", "carrier_density", "ion_mobility", "symmetry_breaking")
        for field in fields:
            for value in (-0.01, 1.01, float("nan"), float("inf"), -float("inf"), True):
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(ValueError, field):
                        evaluate_material(replace(base, **{field: value}))
            for value in (0.0, 1.0):
                with self.subTest(field=field, value=value):
                    result = evaluate_material(replace(base, **{field: value}))
                    self.assertTrue(math.isfinite(result.lambda_curvature))

    def test_temperature_and_signed_inputs(self) -> None:
        base = demo_materials()[0]
        for value in (0, -1, float("nan"), float("inf"), -float("inf"), False):
            with self.subTest(temperature=value):
                with self.assertRaisesRegex(ValueError, "temperature_K"):
                    evaluate_material(replace(base, temperature_K=value))
        for field in ("electric_field", "temperature_gradient", "strain"):
            for value in (float("nan"), float("inf"), -float("inf")):
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(ValueError, field):
                        evaluate_material(replace(base, **{field: value}))
            signed = evaluate_material(replace(base, **{field: -0.25}))
            positive = evaluate_material(replace(base, **{field: 0.25}))
            self.assertEqual(signed, positive)

    def test_demo_writes_csv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "demo.csv"
            responses = run_demo(str(output))
            self.assertTrue(output.exists())
            self.assertEqual(len(responses), len(demo_materials()))
            self.assertIn("reciprocity_gap", output.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


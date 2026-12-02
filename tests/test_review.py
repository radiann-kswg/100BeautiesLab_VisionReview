import unittest

from beauty_review.final import FinalReview
from beauty_review.laterality import check_edit
from beauty_review.mixing import mixed_issues
from beauty_review.measure import measure


class SharedReviewTests(unittest.TestCase):
    def test_incomplete_or_new_category_cannot_replace_original(self):
        original = FinalReview()
        original.add("25", "番号", "左右")
        original.add("25", "番号", "大きさ")
        different = FinalReview()
        different.add("52", "番号", "大きさ")
        self.assertFalse(different.improves(original))
        self.assertFalse(FinalReview(complete=False).improves(original))
        self.assertTrue(FinalReview().improves(original))

    def test_side_edit_requires_preserved_composition(self):
        def vision(prompt, images):
            return dict(sides_correct=True, whole_mirrored=False, text_preserved=True, rest_preserved=False)
        self.assertFalse(check_edit("original.png", "candidate.png", ["番号"], vision, allow_mirror=False)["accepted"])

    def test_joint_count_has_no_design_inputs(self):
        def vision(prompt, images):
            self.assertIn("members", prompt)
            self.assertEqual(images, [("数える対象の画像", "joint.png")])
            return {"tail_tips": [], "figure_count": 1, "numbers": [],
                    "members": [{"position": "画面右", "tail_tips": []}]}
        self.assertEqual(measure("joint.png", vision, joint=True)["members"][0]["position"], "画面右")
        self.assertIn("error", measure("joint.png", lambda *_: {}, joint=True))

    def test_mixing_requires_valid_json_shape(self):
        self.assertEqual(mixed_issues({"mixed": ["", "混色"]}), ["混色"])
        with self.assertRaises(ValueError):
            mixed_issues({"mixed": [123]})

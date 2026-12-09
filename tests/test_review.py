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

    def test_tail_prompt_covers_segmented_and_braided_without_expected_counts(self):
        from beauty_review.measure import PROMPTS
        base, joint = PROMPTS["current"]
        for word in ("分節", "編み", "房", "unclear_tails"):
            self.assertIn(word, base)
        self.assertIn("unattributed_tails", joint)
        self.assertNotIn("分節", PROMPTS["legacy"][0])

    def test_joint_tail_comparison_separates_swap_and_occlusion(self):
        from beauty_review.measure import compare_prompts, compare_tails
        measured = {"tail_tips": [{}] * 5, "figure_count": 2, "numbers": [],
                    "unattributed_tails": [{"position": "中央", "reason": "重なり"}],
                    "members": [{"position": "左", "visible_number": "1", "tail_tips": [{}] * 3},
                                {"position": "右", "visible_number": "2", "tail_tips": [{}]}]}
        result = compare_tails(measured, {"1": 1, "2": 4})
        self.assertEqual((result["exact"], result["missed"], result["extra"]), (0, 3, 2))
        self.assertEqual((result["swapped"], result["unattributed"], result["missed_unexplained"]), (2, 1, 0))
        single = compare_tails({"tail_tips": [{"shape": "分節"}] * 3, "figure_count": 1, "numbers": []}, {"": 3})
        self.assertEqual(single["exact"], 1)

        def vision(prompt, images):
            return {"tail_tips": [{}] * (3 if "分節" in prompt else 0), "figure_count": 1, "numbers": []}
        both = compare_prompts([("fuji.png", {"": 3}, False)], vision)
        self.assertEqual([both[k][0]["exact"] for k in ("legacy", "current")], [0, 1])
        self.assertIn("error", compare_tails(measure("x.png", lambda *_: {}), {"": 1}))

    def test_mixing_requires_valid_json_shape(self):
        self.assertEqual(mixed_issues({"mixed": ["", "混色"]}), ["混色"])
        with self.assertRaises(ValueError):
            mixed_issues({"mixed": [123]})



class StyleTests(unittest.TestCase):
    def test_style_match_scores_candidates_together(self):
        from beauty_review.style import keeps_colour, style_match
        seen = []

        def vision(prompt, images):
            seen.append(images)
            return {"candidates": [{"index": 2, "score": 4, "differences": []},
                                   {"index": 1, "score": 2, "differences": ["光沢が強い", ""]}]}
        result = style_match(["a.png", "b.png"], ["official.png"], vision)
        self.assertEqual(result, [{"score": 2, "differences": ["光沢が強い"]}, {"score": 4, "differences": []}])
        self.assertEqual(seen[0], [("候補1", "a.png"), ("候補2", "b.png"), ("公式画像", "official.png")])
        self.assertEqual([keeps_colour(row) for row in result], [False, True])

    def test_unreadable_style_keeps_colour(self):
        from beauty_review.style import keeps_colour, style_match
        self.assertEqual(style_match([], ["official.png"], lambda *_: {}), [])
        self.assertIn("error", style_match(["a.png"], [], lambda *_: {})[0])
        missing = style_match(["a.png", "b.png"], ["official.png"],
                              lambda *_: {"candidates": [{"index": 1, "score": 4, "differences": []}]})
        self.assertTrue(all("error" in row and keeps_colour(row) for row in missing))

    def test_duplicate_style_indices_keep_colour(self):
        from beauty_review.style import keeps_colour, style_match

        def vision(prompt, images):
            return {"candidates": [
                {"index": 1, "score": 4},
                {"index": 2, "score": 3},
                {"index": 1, "score": 2},
            ]}

        result = style_match(["a.png", "b.png"], ["official.png"], vision)
        self.assertEqual(len(result), 2)
        self.assertTrue(all("error" in row and keeps_colour(row) for row in result))

    def test_borderline_is_only_the_threshold_score(self):
        from beauty_review.style import STYLE_PASS, borderline, style_prompt
        self.assertEqual([borderline({"score": score}) for score in (2, 3, 4)], [False, True, False])
        self.assertFalse(borderline({"error": "読めない"}))
        self.assertEqual(STYLE_PASS, 3)
        self.assertIn("人物", style_prompt(2))             # 背景と材質は点に入れない
        self.assertIn("背景・材質:", style_prompt(2))

import unittest

from beauty_review.final import FinalReview
from beauty_review.laterality import check_edit
from beauty_review.mixing import mixed_issues
from beauty_review.measure import compare_measurement_prompts, measure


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
            self.assertIn("分節尾", prompt)
            self.assertIn("編み束", prompt)
            self.assertEqual(images, [("数える対象の画像", "joint.png")])
            return {"tail_tips": [], "figure_count": 1, "numbers": [],
                    "members": [{"position": "画面右", "tail_tips": []}]}
        self.assertEqual(measure("joint.png", vision, joint=True)["members"][0]["position"], "画面右")
        self.assertIn("error", measure("joint.png", lambda *_: {}, joint=True))

    def test_compare_measurement_prompts_records_unassigned_and_misattribution(self):
        samples = [
            {"image": "fuji_tread_joint.png", "expected_tail_tips": 4, "expected_member_counts": {"1": 1, "2": 3}},
            {"image": "trinitya_joint.png", "expected_tail_tips": 5, "expected_member_counts": {"3": 2, "4": 3}},
        ]

        def vision(prompt, images):
            image = images[0][1]
            is_legacy = "根元から先端へ細くなる毛の束" in prompt
            if image == "fuji_tread_joint.png":
                if is_legacy:
                    return {"tail_tips": [], "figure_count": 2, "numbers": [],
                            "members": [{"position": "左", "visible_number": "1", "tail_tips": []},
                                        {"position": "右", "visible_number": "2", "tail_tips": []}]}
                return {"tail_tips": [{"position": "中央で重なり", "reason": "overlap"}], "figure_count": 2, "numbers": [],
                        "members": [{"position": "左", "visible_number": "1", "tail_tips": [{"position": "左下"}]},
                                    {"position": "右", "visible_number": "2", "tail_tips": [{"position": "右上"}, {"position": "右下"}]}]}
            if image == "trinitya_joint.png":
                if is_legacy:
                    return {"tail_tips": [{"position": "中央"}], "figure_count": 2, "numbers": [],
                            "members": [{"position": "左", "visible_number": "3", "tail_tips": [{"position": "左上"}]},
                                        {"position": "右", "visible_number": "4", "tail_tips": [{"position": "右上"}]}]}
                return {"tail_tips": [], "figure_count": 2, "numbers": [],
                        "members": [{"position": "左", "visible_number": "3", "tail_tips": [{"position": "左上"}, {"position": "左下"}, {"position": "左中央"}]},
                                    {"position": "右", "visible_number": "4", "tail_tips": [{"position": "右上"}, {"position": "右下"}]}]}
            raise AssertionError(f"unexpected image: {image}")

        compared = compare_measurement_prompts(samples, vision, joint=True)

        self.assertEqual(compared[0]["legacy_metrics"]["observed_total"], 0)
        self.assertEqual(compared[0]["legacy_metrics"]["missed"], 4)
        self.assertEqual(compared[0]["current_metrics"]["observed_total"], 4)
        self.assertEqual(compared[0]["current_metrics"]["unassigned"], 1)
        self.assertEqual(compared[0]["current_metrics"]["misattributed"], 0)
        self.assertFalse(compared[0]["current_metrics"]["exact_match"])

        self.assertEqual(compared[1]["current_metrics"]["observed_total"], 5)
        self.assertEqual(compared[1]["current_metrics"]["unassigned"], 0)
        self.assertEqual(compared[1]["current_metrics"]["misattributed"], 1)
        self.assertEqual(compared[1]["current_metrics"]["member_missed"], {"4": 1})
        self.assertEqual(compared[1]["current_metrics"]["member_extra"], {"3": 1})
        self.assertFalse(compared[1]["current_metrics"]["exact_match"])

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

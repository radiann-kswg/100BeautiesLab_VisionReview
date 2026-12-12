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
            self.assertEqual(images, [("数える対象の画像", "joint.png")])
            return {"tail_tips": [], "figure_count": 1, "numbers": [],
                    "members": [{"position": "画面右", "tail_tips": []}]}
        self.assertEqual(measure("joint.png", vision, joint=True)["members"][0]["position"], "画面右")
        self.assertIn("error", measure("joint.png", lambda *_: {}, joint=True))

    def test_count_prompt_excludes_non_tail_tassels(self):
        # 物品化では物の房飾りが尾の先端に見えやすい。旧版の除外を現行の計測文にも残す
        prompts = []
        measure("draft.png", lambda prompt, _: prompts.append(prompt) or {})
        for excluded in ("髪", "リボン", "衣装飾り", "物の房飾り"):
            self.assertIn(excluded, prompts[0])

    def test_joint_comparison_counts_global_tips_once_and_uses_labelled_positions(self):
        def vision(prompt, images):
            current = "分節" in prompt
            self.assertEqual("unclear_tails" in prompt, current)
            self.assertEqual("該当する1体の tail_tips" in prompt, current)
            left = {"position": "左端"}
            right = [{"position": f"右端 {i}"} for i in range(3)]
            # 合同ログと同じく、全体と個体別の両方に同じ末端がある。
            return {"tail_tips": [left, *right], "figure_count": 2, "numbers": [],
                    "members": [{"position": "左", "visible_number": "2", "tail_tips": [left]},
                                {"position": "右", "visible_number": "2", "tail_tips": right}]}

        labels = {"左": "Fuji", "右": "Treidre"}
        result = compare_measurement_prompts([{
            "image": "joint.png", "expected_tail_tips": 4,
            "expected_member_counts": {"Fuji": 1, "Treidre": 3},
            "member_positions": {"legacy": labels, "current": labels},
        }], vision, joint=True)[0]
        for version in ("legacy", "current"):
            metrics = result[f"{version}_metrics"]
            self.assertEqual((metrics["observed_total"], metrics["unassigned"]), (4, 0))
            self.assertTrue(metrics["exact_match"])

    def test_joint_comparison_can_replay_a_legacy_response_without_a_current_response(self):
        left = {"position": "左端"}
        right = [{"position": f"右端 {i}"} for i in range(3)]
        saved_response = {
            "tail_tips": [left, *right], "figure_count": 2, "numbers": [],
            "members": [{"position": "左", "tail_tips": [left]},
                        {"position": "右", "tail_tips": right}],
        }

        def replay(prompt, images):
            self.assertEqual(images, [("数える対象の画像", "side_retry.png")])
            if "unclear_tails" in prompt:
                raise LookupError("現行プロンプトの保存応答なし")
            return saved_response

        result = compare_measurement_prompts([{
            "image": "side_retry.png", "expected_tail_tips": 4,
            "expected_member_counts": {"Fuji": 1, "Treidre": 3},
            "member_positions": {"legacy": {"左": "Fuji", "右": "Treidre"}},
        }], replay, joint=True)[0]
        self.assertEqual(result["legacy"], saved_response)
        self.assertTrue(result["legacy_metrics"]["exact_match"])
        self.assertIsNone(result["legacy_metrics"]["unclear"])
        self.assertEqual(result["current_metrics"], {"error": "現行プロンプトの保存応答なし"})

    def test_joint_comparison_keeps_member_discrepancies_separate(self):
        def vision(prompt, images):
            return {"tail_tips": [{"position": "中央"}, {"position": "右外側"}],
                    "unclear_tails": [{"position": "奥", "reason": "遮蔽"}],
                    "figure_count": 2, "numbers": [],
                    "members": [{"position": "左", "tail_tips": []},
                                {"position": "右", "tail_tips": [{"position": "右外側"}]}]}

        result = compare_measurement_prompts([{
            "image": "joint.png", "expected_tail_tips": 2,
            "expected_member_counts": {"Fuji": 1, "Treidre": 0},
            "member_positions": {"current": {"左": "Fuji", "右": "Treidre"}},
        }], vision, joint=True)[0]
        metrics = result["current_metrics"]
        self.assertEqual((metrics["unassigned"], metrics["unclear"]), (1, 1))
        self.assertEqual(metrics["member_missed"], {"Fuji": 1})
        self.assertEqual(metrics["member_extra"], {"Treidre": 1})
        self.assertFalse(metrics["exact_match"])
        self.assertTrue(result["legacy_metrics"]["member_comparison_unverified"])

    def test_joint_comparison_checks_unique_global_tip_assignments(self):
        left = {"position": "先端A"}
        right = {"position": "先端B"}
        labels = {"左": "Fuji", "右": "Treidre"}
        sample = {"image": "joint.png", "expected_tail_tips": 2,
                  "expected_member_counts": {"Fuji": 1, "Treidre": 1},
                  "member_positions": {"legacy": labels, "current": labels}}

        for name, global_tips, right_tip, verified in (
            ("distinct", [left, right], right, True),
            ("duplicate assignment", [left, right], left, False),
            ("unknown assignment", [left, right], {"position": "先端C"}, False),
            ("duplicate global position", [left, left], left, False),
        ):
            with self.subTest(name=name):
                def vision(*_):
                    return {"tail_tips": global_tips, "figure_count": 2, "numbers": [],
                            "members": [{"position": "左", "tail_tips": [left]},
                                        {"position": "右", "tail_tips": [right_tip]}]}

                result = compare_measurement_prompts([sample], vision, joint=True)[0]
                for version in ("legacy", "current"):
                    metrics = result[f"{version}_metrics"]
                    self.assertEqual(metrics["unassigned"], 0 if verified else 1)
                    self.assertEqual(metrics["inconsistent_member_total"], not verified)
                    self.assertEqual(metrics["exact_match"], verified)

    def test_single_comparison_ignores_members(self):
        def vision(*_):
            return {"tail_tips": [], "figure_count": 1, "numbers": [], "members": None}

        result = compare_measurement_prompts([{"image": "single.png", "expected_tail_tips": 0}], vision)[0]
        for version in ("legacy", "current"):
            self.assertTrue(result[f"{version}_metrics"]["exact_count"])

    def test_comparison_validates_expected_counts_before_calling_vision(self):
        calls = []
        with self.assertRaisesRegex(ValueError, "expected_tail_tips"):
            compare_measurement_prompts([
                {"image": "valid.png", "expected_tail_tips": 1},
                {"image": "invalid.png", "expected_tail_tips": "1"},
            ], lambda *args: calls.append(args))
        self.assertEqual(calls, [])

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

    def test_screening_is_short_and_stops_retry_loop(self):
        from beauty_review.screening import chat_review_prompt, next_step, screen
        self.assertIn("赤い髪", chat_review_prompt("赤い髪 "))
        ng = screen("a.png", lambda prompt, images: {"ok": False, "reason": "尾" * 100, "extra": 1})
        self.assertEqual(ng, {"ok": False, "reason": "尾" * 40})
        self.assertEqual(next_step(ng, 0), "retry")
        self.assertEqual(next_step(ng, 1), "manual")
        self.assertEqual(next_step(screen("a.png", lambda *_: {}), 0), "manual")
        self.assertEqual(next_step({"ok": True}, 5), "accept")

    def test_screening_callback_error_goes_to_manual_review(self):
        from json import JSONDecodeError
        from beauty_review.screening import next_step, screen

        def unreadable(*_):
            raise JSONDecodeError("invalid response", "", 0)

        verdict = screen("a.png", unreadable)
        self.assertEqual(verdict, {"ok": False, "reason": "判定不能", "error": True})
        self.assertEqual(next_step(verdict, 0), "manual")

    def test_screening_shrinks_image_and_keeps_aspect_ratio(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from beauty_review.screening import shrink

        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow は screening の任意依存")
        with TemporaryDirectory() as directory:
            source = Path(directory) / "source.png"
            target = Path(directory) / "target.png"
            Image.new("RGB", (1600, 800)).save(source)
            self.assertEqual(shrink(source, target), target)
            with Image.open(target) as result:
                self.assertEqual(result.size, (768, 384))
            with Image.open(source) as original:
                self.assertEqual(original.size, (1600, 800))

    def test_screening_identifies_missing_optional_dependency(self):
        from unittest.mock import patch
        from beauty_review.screening import shrink

        with patch.dict("sys.modules", {"PIL": None}):
            with self.assertRaisesRegex(ImportError, r"beauty-review\[screening\]"):
                shrink("source.png", "target.png")

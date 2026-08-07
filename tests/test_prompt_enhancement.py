import unittest
from pathlib import Path

from modules.prompt_enhancement import (
    SAFE_FIDELITY_SUFFIX,
    constrain_prompt_enhancement,
)


SOURCE = (
    "Exactly two red foxes sit beneath one blue umbrella beside exactly one "
    "yellow bicycle, eye-level 50mm photograph."
)


class TestPromptEnhancementConstraints(unittest.TestCase):
    def test_accepts_source_verbatim_with_safe_visual_terms(self):
        candidate = f"{SOURCE}, soft natural lighting, realistic textures, clean composition"

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertEqual(result, candidate)
        self.assertFalse(constrained)

    def test_rejects_a_rewrite_that_removes_or_invents_entities(self):
        candidate = (
            "Add a narrow stream and three gray trees. Remove the bicycle. "
            "Exactly two red foxes sit beneath one blue umbrella."
        )

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertTrue(result.startswith(SOURCE))
        self.assertTrue(result.casefold().endswith(SAFE_FIDELITY_SUFFIX.casefold()))
        self.assertNotIn("stream", result)
        self.assertNotIn("Remove", result)
        self.assertTrue(constrained)

    def test_rejects_new_entities_even_when_source_is_preserved_verbatim(self):
        candidate = f"{SOURCE}, add a narrow stream and three gray trees"

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertTrue(result.startswith(SOURCE))
        self.assertNotIn("stream", result)
        self.assertNotIn("trees", result)
        self.assertTrue(constrained)

    def test_rejects_repeating_an_existing_entity_in_the_suffix(self):
        candidate = f"{SOURCE}, exactly one additional bicycle in soft lighting"

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertNotIn("additional bicycle", result)
        self.assertTrue(constrained)

    def test_rejects_a_generic_added_subject(self):
        candidate = f"{SOURCE}, a subject in cinematic light"

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertNotIn("a subject in cinematic light", result)
        self.assertTrue(constrained)

    def test_rejects_quoted_suffix_text(self):
        candidate = f'{SOURCE}, "clean" cinematic lighting'

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertNotIn('"clean"', result)
        self.assertTrue(constrained)

    def test_allows_a_visual_craft_only_suffix(self):
        candidate = f"{SOURCE}, soft natural lighting, shallow depth of field"

        result, constrained = constrain_prompt_enhancement(SOURCE, candidate)

        self.assertEqual(result, candidate)
        self.assertFalse(constrained)

    def test_terminal_punctuation_does_not_create_a_dot_comma(self):
        result, constrained = constrain_prompt_enhancement(SOURCE, "unsafe rewrite")

        self.assertNotIn(".,", result)
        expected_suffix = SAFE_FIDELITY_SUFFIX[0].upper() + SAFE_FIDELITY_SUFFIX[1:]
        self.assertEqual(result, f"{SOURCE} {expected_suffix}")
        self.assertTrue(constrained)

    def test_web_enhancement_uses_the_shared_model_operation_lock(self):
        project_root = Path(__file__).resolve().parents[1]
        source = (project_root / "webui.py").read_text(
            encoding="utf-8"
        )
        worker_source = (project_root / "modules" / "async_worker.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("with model_operation_lock:", source)
        self.assertIn("enhance_button: gr.update(interactive=False)", source)
        self.assertGreaterEqual(worker_source.count("with model_operation_lock:"), 2)


if __name__ == "__main__":
    unittest.main()

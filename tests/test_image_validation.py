import unittest
from unittest.mock import patch

import numpy as np

from outfit_ia import clip
from outfit_ia.recommendations import (
    ImagemNaoCompativelError,
    recomendar_look,
)


class ImageValidationTests(unittest.TestCase):
    @patch("outfit_ia.clip.extrair_embedding_texto")
    def test_rejects_animal_image(self, extract_text_embedding):
        extract_text_embedding.side_effect = lambda prompt: (
            np.array([1.0, 0.0])
            if prompt in clip.PROMPTS_OUTROS
            else np.array([0.0, 1.0])
        )

        self.assertFalse(clip.imagem_e_de_roupa(np.array([1.0, 0.0])))

    @patch("outfit_ia.clip.extrair_embedding_texto")
    def test_accepts_clothing_image(self, extract_text_embedding):
        extract_text_embedding.side_effect = lambda prompt: (
            np.array([1.0, 0.0])
            if prompt in clip.PROMPTS_ROUPA
            else np.array([0.0, 1.0])
        )

        self.assertTrue(clip.imagem_e_de_roupa(np.array([1.0, 0.0])))

    @patch("outfit_ia.recommendations.imagem_e_de_roupa", return_value=False)
    @patch("outfit_ia.recommendations.extrair_embedding", return_value=np.ones(512))
    def test_does_not_recommend_for_unrelated_image(
        self, _extract_embedding, _image_is_clothing
    ):
        with self.assertRaises(ImagemNaoCompativelError):
            recomendar_look(None, "Masculino", "Parte de Cima", None, None, None)


if __name__ == "__main__":
    unittest.main()

import unittest

import numpy as np

from services import clip_service


def _vetor(indices_ativos, dim=512):
    vetor = np.zeros(dim, dtype=np.float32)
    vetor[indices_ativos] = 1.0
    return vetor


class ImageValidationTests(unittest.TestCase):
    """Testes da classificação zero-shot 'é peça de roupa?' sem carregar o CLIP."""

    def setUp(self):
        self._prompts_original = clip_service._prompts_emb

    def tearDown(self):
        clip_service._prompts_emb = self._prompts_original

    def _configurar_prompts(self, roupa_idx, outro_idx):
        """Injeta embeddings artificiais: prompts de roupa apontam para roupa_idx,
        prompts de 'outro' apontam para outro_idx."""
        clip_service._prompts_emb = {
            "roupa": np.stack([_vetor([roupa_idx])] * len(clip_service.PROMPTS_VALIDACAO["roupa"])),
            "outro": np.stack([_vetor([outro_idx])] * len(clip_service.PROMPTS_VALIDACAO["outro"])),
        }

    def test_accepts_clothing_image(self):
        self._configurar_prompts(roupa_idx=0, outro_idx=1)
        rotulo, _ = clip_service.classificar_imagem_geral(_vetor([0]))
        self.assertEqual(rotulo, "roupa")

    def test_rejects_animal_image(self):
        self._configurar_prompts(roupa_idx=0, outro_idx=1)
        rotulo, _ = clip_service.classificar_imagem_geral(_vetor([1]))
        self.assertEqual(rotulo, "outro")

    def test_rejects_ambiguous_image_below_min_similarity(self):
        self._configurar_prompts(roupa_idx=0, outro_idx=1)
        # Imagem ortogonal a todos os prompts: similaridade 0 < 0.20
        rotulo, _ = clip_service.classificar_imagem_geral(_vetor([2]))
        self.assertEqual(rotulo, "outro")

    def test_rejects_when_outro_prompt_wins(self):
        self._configurar_prompts(roupa_idx=0, outro_idx=1)
        # Mistura 50/50 entre roupa e outro: margem ~0 < 0.01
        img = _vetor([0, 1]) / np.sqrt(2)
        rotulo, _ = clip_service.classificar_imagem_geral(img)
        self.assertEqual(rotulo, "outro")


if __name__ == "__main__":
    unittest.main()

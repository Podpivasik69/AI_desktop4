from diffusers import StableDiffusionPipeline
from googletrans import Translator
import torch
import gc


class ImageGenerator:
    def __init__(self):
        self.model_cache = {}
        self.current_model = None

    def get_models(self):
        return {
            'Waifu Diffusion': 'hakurei/waifu-diffusion',
            'MeinaMix': 'Meina/MeinaMix_V11',
            'Anything V5': 'stablediffusionapi/anything-v5',
            'Stable Diffusion v1.5': 'runwayml/stable-diffusion-v1-5'
        }

    def translate_prompt(self, text):
        try:
            translator = Translator()
            return translator.translate(text, src='ru', dest='en').text
        except:
            return text

    def generate(self, prompt, model_name, quality, progress_callback=None):
        try:
            models = self.get_models()
            model_id = models[model_name]
            if progress_callback:
                progress_callback(10)

            if model_id not in self.model_cache:
                pipe = StableDiffusionPipeline.from_pretrained(
                    model_id,
                    torch_dtype=torch.float32,
                    safety_checker=None,
                    requires_safety_checker=False,
                )
                self.model_cache[model_id] = pipe

            pipe = self.model_cache[model_id]

            if progress_callback:
                progress_callback(25)

            english_prompt = self.translate_prompt(prompt)

            if progress_callback:
                progress_callback(40)

            quality_settings = self.get_quality_settings(quality)
            total_steps = quality_settings['steps']
            class Callback:
                def __init__(self, progress_callback, total_steps):
                    self.progress_callback = progress_callback
                    self.total_steps = total_steps
                    self.step = 0

                def __call__(self, pipe, step, timestep, callback_kwargs):
                    self.step += 1
                    progress = 40 + int((self.step / self.total_steps) * 60)
                    if self.progress_callback:
                        self.progress_callback(min(progress, 99))
                    return callback_kwargs

            callback = Callback(progress_callback, total_steps)

            image = pipe(
                english_prompt,
                num_inference_steps=total_steps,
                callback_on_step_end=callback
            ).images[0]

            if progress_callback:
                progress_callback(100)

            return image

        except Exception as e:
            if progress_callback:
                progress_callback(0)
            raise Exception(f"Ошибка генерации: {str(e)}")
        finally:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    def get_quality_settings(self, quality):
        quality_presets = {
            'Быстрое (512x512)': {'steps': 20, 'width': 512, 'height': 512},
            'Среднее (640x640)': {'steps': 30, 'width': 640, 'height': 640},
            'Высокое (768x768)': {'steps': 40, 'width': 768, 'height': 768}
        }
        return quality_presets.get(quality, quality_presets['Среднее (640x640)'])

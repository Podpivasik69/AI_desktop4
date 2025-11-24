from datetime import datetime
import json
import os


class Storage:
    def __init__(self):
        self.data_dir = "data"
        self.images_dir = os.path.join(self.data_dir, "images")
        self.archive_dir = os.path.join(self.data_dir, "archive")
        self.history_file = os.path.join(self.data_dir, "history.json")

        self.setup_directories()

    def setup_directories(self):
        os.makedirs(self.images_dir, exist_ok=True)
        os.makedirs(self.archive_dir, exist_ok=True)

        if not os.path.exists(self.history_file):
            with open(self.history_file, 'w') as f:
                json.dump({"generations": []}, f)

    def save_image(self, image, prompt, model, quality):
        timestamp = int(datetime.now().timestamp())
        filename = f"img_{timestamp}.png"
        filepath = os.path.join(self.images_dir, filename)
        image.save(filepath)
        generation_data = {
            "filename": filename,
            "prompt": prompt,
            "model": model,
            "quality": quality,
            "timestamp": timestamp,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M")
        }

        with open(self.history_file, 'r+') as f:
            data = json.load(f)
            data["generations"].append(generation_data)
            f.seek(0)
            json.dump(data, f, indent=2)

        return filename

    def get_all_images(self):
        try:
            with open(self.history_file, 'r') as f:
                data = json.load(f)

            images = []
            for generation in data["generations"]:
                filename = generation["filename"]
                filepath = os.path.join(self.images_dir, filename)
                if os.path.exists(filepath):
                    images.append({
                        "path": filepath,
                        "filename": filename,
                        "prompt": generation["prompt"],
                        "model": generation["model"],
                        "quality": generation["quality"],
                        "timestamp": generation["timestamp"],
                        "date": generation["date"]
                    })

            return images
        except Exception as e:
            print(f"Ошибка загрузки изображений: {e}")
            return []

    def move_to_archive(self, filename):
        src = os.path.join(self.images_dir, filename)
        dst = os.path.join(self.archive_dir, filename)

        if os.path.exists(src):
            os.rename(src, dst)
            return True
        return False

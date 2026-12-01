
from pathlib import Path
from PIL import Image

REPOSITORY = Path("./artwork")
TARGET_SIZE = (1602, 2382)

SUPPORTED_FORMATS = {
    ".jpg", ".jpeg", ".png", ".bmp",
    ".tiff", ".tif", ".webp", ".gif"
}


def process_image(path):
    try:
        with Image.open(path) as img:
            img = img.convert("RGB")

            target_ratio = TARGET_SIZE[0] / TARGET_SIZE[1]
            image_ratio = img.width / img.height

            # Center crop to target aspect ratio
            if image_ratio > target_ratio:
                new_width = int(img.height * target_ratio)
                left = (img.width - new_width) // 2
                img = img.crop((left, 0, left + new_width, img.height))
            else:
                new_height = int(img.width / target_ratio)
                top = (img.height - new_height) // 2
                img = img.crop((0, top, img.width, top + new_height))

            # Resize
            img = img.resize(TARGET_SIZE, Image.Resampling.LANCZOS)

            # Save as PNG with the same filename
            output_path = path.with_suffix(".png")
            img.save(output_path, "PNG")

            # Remove original if extension changed
            if path != output_path:
                path.unlink()

            print(f"Processed: {path}")

    except Exception as e:
        print(f"Error processing {path}: {e}")


def main():
    for path in REPOSITORY.rglob("*"):
        if path.is_file() and path.suffix.lower() in SUPPORTED_FORMATS:
            process_image(path)


if __name__ == "__main__":
    main()

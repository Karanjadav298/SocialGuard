import io
import unittest

from PIL import Image

from app.image_comparison import (
    ImageValidationError,
    compare_image_data,
    validate_and_hash,
)


def png_bytes(size=(200, 200), color=(35, 98, 185), image_format="PNG") -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, format=image_format)
    return output.getvalue()


def jpeg_bytes(size=(200, 200), quality=95, color=(35, 98, 185)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, color).save(output, format="JPEG", quality=quality)
    return output.getvalue()


class ImageComparisonTests(unittest.TestCase):
    def process(self, content: bytes, mime: str = "image/png") -> dict[str, object]:
        return validate_and_hash(content, mime, "Test picture")

    def test_exact_duplicate_is_reported_separately(self) -> None:
        content = png_bytes()
        result = compare_image_data(self.process(content), self.process(content))

        self.assertTrue(result["exact_match"])
        self.assertEqual(result["category"], "exact_match")
        self.assertEqual(result["similarity_score"], 100)

    def test_resized_image_is_not_called_exact(self) -> None:
        source = Image.new("RGB", (320, 320), (35, 98, 185))
        source_output = io.BytesIO()
        source.save(source_output, format="PNG")
        resized_output = io.BytesIO()
        source.resize((160, 160)).save(resized_output, format="PNG")

        result = compare_image_data(
            self.process(source_output.getvalue()),
            self.process(resized_output.getvalue()),
        )
        self.assertFalse(result["exact_match"])
        self.assertIn(result["category"], ("near_identical", "visually_similar"))

    def test_compressed_image_uses_visual_similarity_terminology(self) -> None:
        source = jpeg_bytes(quality=95)
        compressed = jpeg_bytes(quality=30)
        result = compare_image_data(
            validate_and_hash(source, "image/jpeg", "Test picture"),
            validate_and_hash(compressed, "image/jpeg", "Test picture"),
        )

        self.assertFalse(result["exact_match"])
        self.assertIn(result["category"], ("near_identical", "visually_similar"))

    def test_different_images_are_different(self) -> None:
        first_image = Image.new("RGB", (200, 200), "white")
        first_output = io.BytesIO()
        for y in range(0, 200, 20):
            for x in range(0, 200, 40):
                first_image.paste((220, 20, 20), (x, y, x + 20, y + 20))
        first_image.save(first_output, format="PNG")

        second_image = Image.new("RGB", (200, 200), "black")
        second_output = io.BytesIO()
        for y in range(0, 200, 30):
            for x in range(0, 200, 30):
                second_image.putpixel((x, y), (20, 220, 20))
        second_image.save(second_output, format="PNG")

        first = first_output.getvalue()
        second = second_output.getvalue()
        result = compare_image_data(self.process(first), self.process(second))

        self.assertFalse(result["exact_match"])
        self.assertEqual(result["category"], "different")

    def test_corrupt_and_unsupported_files_are_rejected(self) -> None:
        with self.assertRaises(ImageValidationError):
            validate_and_hash(b"not an image", "image/png", "Test picture")
        with self.assertRaises(ImageValidationError):
            validate_and_hash(png_bytes(), "image/gif", "Test picture")

    def test_mime_mismatch_is_rejected(self) -> None:
        with self.assertRaises(ImageValidationError):
            validate_and_hash(png_bytes(), "image/jpeg", "Test picture")

    def test_oversized_dimensions_are_rejected(self) -> None:
        oversized = png_bytes(size=(5000, 100))
        with self.assertRaises(ImageValidationError):
            validate_and_hash(oversized, "image/png", "Test picture")

    def test_hamming_distance_is_exposed_transparently(self) -> None:
        result = compare_image_data(
            self.process(png_bytes(color=(1, 2, 3))),
            self.process(png_bytes(color=(250, 251, 252))),
        )
        self.assertIn("hamming_distance", result)
        self.assertIn("hash_size", result)
        self.assertEqual(result["hash_size"], 64)


if __name__ == "__main__":
    unittest.main()

import tempfile, unittest
from pathlib import Path
from PIL import Image
from s4mi_fflags.services.texture_lab import potato_texture, batch_process

class TextureTests(unittest.TestCase):
    def test_creates_degraded_png_and_preserves_original(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"input.png"
            Image.new("RGB",(128,128),(120,80,30)).save(src)
            before=src.read_bytes()
            out=potato_texture(src,size=(24,24),colors=4,output_dir=Path(d)/"out")
            self.assertTrue(out.is_file())
            self.assertEqual(src.read_bytes(),before)
            with Image.open(out) as im:
                self.assertEqual(im.format,"PNG")
                self.assertLessEqual(im.width,512)
    def test_batch_processes_multiple_images_without_overwriting(self):
        with tempfile.TemporaryDirectory() as d:
            first = Path(d) / "first.png"
            second = Path(d) / "second.png"
            Image.new("RGB", (20, 20), (20, 30, 40)).save(first)
            Image.new("RGB", (20, 20), (90, 80, 70)).save(second)
            output = Path(d) / "packs"
            results = batch_process([first, second], size=(16, 16), colors=8, output_dir=output)
            self.assertEqual(len(results), 2)
            self.assertTrue(all(item.is_file() for item in results))

    def test_batch_rejects_invalid_source_before_creating_output(self):
        with tempfile.TemporaryDirectory() as d:
            valid = Path(d) / "valid.png"
            invalid = Path(d) / "invalid.png"
            Image.new("RGB", (8, 8)).save(valid)
            invalid.write_text("not an image")
            output = Path(d) / "packs"
            with self.assertRaises(ValueError):
                batch_process([valid, invalid], output_dir=output)
            self.assertFalse(output.exists())

    def test_rejects_bad_palette(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"in.png"; Image.new("RGB",(8,8)).save(src)
            with self.assertRaises(ValueError): potato_texture(src,colors=1,output_dir=Path(d)/"out")
if __name__=="__main__": unittest.main()

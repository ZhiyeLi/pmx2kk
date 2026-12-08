import importlib.util,tempfile,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('texture_paths',Path(__file__).resolve().parents[1]/'pmx2kk_export/texture_paths.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class TexturePaths(unittest.TestCase):
    def test_unique_extension_recovery_without_source_edits(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'face.png';candidate=root/'face.tga';candidate.write_bytes(b'image')
            self.assertEqual(module.alternative_image(source),candidate)
            self.assertFalse(source.exists());self.assertEqual(candidate.read_bytes(),b'image')
    def test_existing_and_ambiguous_are_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'face.png';source.touch();(root/'face.tga').touch()
            self.assertIsNone(module.alternative_image(source));source.unlink();(root/'face.jpg').touch()
            with self.assertRaises(ValueError):module.alternative_image(source)
    def test_no_fuzzy_or_recursive_substitution(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'other.tga').touch();(root/'face.txt').touch()
            (root/'nested').mkdir();(root/'nested/face.tga').touch()
            self.assertIsNone(module.alternative_image(root/'face.png'))

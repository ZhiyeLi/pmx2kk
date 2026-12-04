"""Regression for switching game installations without rewriting old junctions."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/setup'))

spec=importlib.util.spec_from_file_location('store',Path(__file__).resolve().parents[1]/'pmx2kk_export/setup/environment_store.py')
store=importlib.util.module_from_spec(spec);spec.loader.exec_module(store)

class EnvironmentStoreTests(unittest.TestCase):
    def test_wrapper_requires_unique_game_and_resolves_actual_root(self):
        from game_profile import resolve_game
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=self.game(root,'Game')
            self.assertEqual(resolve_game(root),game.resolve())
            self.assertEqual(resolve_game(game),game.resolve())
            self.game(root,'Other')
            with self.assertRaisesRegex(ValueError,'唯一'):resolve_game(root)

    def game(self, root, name):
        game=root/name
        game.mkdir(parents=True,exist_ok=True)
        (game/'Koikatu.exe').write_bytes(b'fixture')
        from game_profile import required_files
        for relative in required_files(game):
            p=game/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(relative.encode())
        return game

    def test_switch_and_return_preserves_previous_data(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=self.game(root,'A');b=self.game(root,'B');config=root/'config'
            old=config/'calibration-game';old.mkdir(parents=True);(old/'legacy').write_text('keep')
            wa=store.select_workspace(config,a);(wa/'measurements').write_text('original')
            wb=store.select_workspace(config,b)
            self.assertNotEqual(wa,wb)
            self.assertEqual(store.select_workspace(config,a),wa)
            self.assertEqual((wa/'measurements').read_text(),'original')
            self.assertEqual((old/'legacy').read_text(),'keep')

    def test_in_place_update_gets_new_calibration(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=self.game(root,'A');before=store.select_workspace(root/'config',game)
            (game/'CharaStudio_Data/Managed/Assembly-CSharp-firstpass.dll').write_bytes(b'patch')
            self.assertNotEqual(before,store.select_workspace(root/'config',game))
            self.assertTrue((before/'installation.json').exists())

    def test_missing_required_asset_has_specific_error(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=self.game(root,'A');(game/'abdata/chara/oo_base.unity3d').unlink()
            with self.assertRaisesRegex(ValueError,'oo_base'):store.select_workspace(root/'config',game)

    def test_modified_identity_record_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);game=self.game(root,'A');folder=store.select_workspace(root/'config',game)
            (folder/'installation.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'指纹冲突'):store.select_workspace(root/'config',game)

    def test_kks_uses_own_executable_bundles_and_dependencies(self):
        from game_profile import detect,required_files
        with tempfile.TemporaryDirectory() as d:
            game=Path(d)/'KKS';game.mkdir();(game/'KoikatsuSunshine.exe').touch()
            for relative in required_files(game):
                p=game/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(relative.encode())
            self.assertEqual(detect(game)['lock'],'dependencies-kks.lock.json')
            files=[r['path'] for r in store.identity(game)['files']]
            self.assertIn('abdata/chara/co_top_01.unity3d',files)
            self.assertIn('UnityPlayer.dll',files)
            self.assertNotIn('Koikatu.exe',files)
            (game/'Koikatu.exe').touch()
            with self.assertRaisesRegex(ValueError,'仅包含一款'):detect(game)

if __name__=='__main__':unittest.main()

import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from source_morphs import semantic_groups,resolve,target_morph


class MorphSemantics(unittest.TestCase):
    def test_blink_composes_both_sides_and_all_material_layers(self):
        keys={f'Eye_7_{side}(CloseA)[{mat}]' for side in 'LR' for mat in ('Face','Lashes')}
        groups=semantic_groups(keys,{})
        name=target_morph('eye_face.f00_def_cl',keys|set(groups))
        self.assertEqual(resolve(name,keys,groups),{k:1. for k in keys})
        self.assertEqual(set(resolve('ウィンク',keys,groups)),{k for k in keys if '_L(' in k})

    def test_ordinals_and_material_names_do_not_change_semantics(self):
        keys={'Eye_103_R(CloseA)[MeshA]','Eye_42_L(CloseA)[MeshB]'}
        self.assertEqual(len(semantic_groups(keys,{})['blink']),2)

    def test_vowels_use_one_authored_amplitude(self):
        keys={'Mouth_23_0(TalkA_A_S)[Face]','Mouth_24_0(TalkA_A_L)[Face]'}
        groups=semantic_groups(keys,{})
        self.assertEqual(groups['あ'],[('Mouth_24_0(TalkA_A_L)[Face]',1.)])
        self.assertNotIn('い',groups)

    def test_all_vowels_and_small_amplitude_fallback(self):
        keys={f'Mouth_{i}_0(TalkA_{v}_S)[Face]' for i,v in enumerate('AIUEO')}
        groups=semantic_groups(keys,{})
        self.assertTrue(set('あいうえお')<=set(groups))

    def test_authored_shape_group_and_explicit_channel_win(self):
        keys={'blink','あ','Eye_2_R(CloseA)[Face]','Eye_2_L(CloseA)[Face]',
              'Mouth_2_0(TalkA_A_L)[Face]'}
        explicit={'ウィンク':[('custom',.5)],'eye_face.f00_def_cl':[('other',.4)]}
        groups=semantic_groups(keys,explicit)
        self.assertNotIn('blink',groups);self.assertNotIn('あ',groups)
        self.assertEqual(groups['ウィンク'],explicit['ウィンク'])
        self.assertEqual(groups['eye_face.f00_def_cl'],explicit['eye_face.f00_def_cl'])
        self.assertEqual(explicit,{'ウィンク':[('custom',.5)],'eye_face.f00_def_cl':[('other',.4)]})

    def test_incomplete_blink_or_unrecognized_tokens_not_guessed(self):
        keys={'Eye_2_L(CloseA)[Face]','Eye_3_R(EyeHideA)[Face]',
              'MyEye_2_R(CloseA)[Face]','Mouth_42_0(ToothHide)[Face]'}
        groups=semantic_groups(keys,{})
        self.assertNotIn('blink',groups);self.assertNotIn('あ',groups)


if __name__=='__main__':unittest.main()

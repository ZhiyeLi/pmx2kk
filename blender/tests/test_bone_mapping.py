import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from core import map_bones


def bone(name,parent=None,**extra):
    return dict(name=name,parent=parent,**extra)


def english_rig():
    bones=[bone('Hip'),bone('Waist','Hip'),bone('Spine','Waist'),
           bone('Chest','Spine'),bone('Neck','Chest'),bone('Head','Neck')]
    for side in ('L','R'):
        for chain,start in [(('Shoulder','Arm','Elbow','Wrist'),'Chest'),
                            (('Thigh','Knee','Ankle','Toe'),'Hip')]:
            for name in chain:
                name+='_'+side; bones.append(bone(name,start));start=name
        for finger in ('Thumb','Index','Middle','Ring','Pinky'):
            parent='Wrist_'+side
            for i in range(1,4):
                name=f'{finger}_{i:02d}_{side}';bones.append(bone(name,parent));parent=name
    return bones


class BoneMapping(unittest.TestCase):
    def test_complete_english_rig_and_torso_subdivisions(self):
        mapping,anchors,missing=map_bones(english_rig())
        self.assertEqual(missing,[])
        self.assertEqual([mapping[n] for n in ('Hip','Waist','Spine','Chest')],
                         ['cf_j_waist01','cf_j_spine01','cf_j_spine02','cf_j_spine03'])
        self.assertEqual(anchors['cf_j_hand_L'],'Wrist_L')
        self.assertEqual(mapping['Thumb_01_R'],'cf_j_thumb01_R')
        self.assertEqual(mapping['Pinky_03_L'],'cf_j_little03_L')

    def test_suffix_prefix_and_separator_variants(self):
        for name in ('Arm_L','Arm.L','L_Arm','L.Arm','LeftArm','arm left','upper_arm_L'):
            self.assertEqual(map_bones([bone(name)])[0][name],'cf_j_arm00_L',name)
        for name in ('Index_02_R','Index02.R','R_Index_02','RightIndex2'):
            self.assertEqual(map_bones([bone(name)])[0][name],'cf_j_index02_R',name)

    def test_mmd_bones_and_deform_anchor_priority_preserved(self):
        bones=[bone(n) for n in ('腰','下半身','上半身','上半身2','左足','左足D','左親指０','右人指１')]
        mapping,anchors,_=map_bones(bones)
        self.assertEqual(mapping['腰'],'cf_j_hips')
        self.assertEqual(anchors['cf_j_waist01'],'下半身')
        self.assertEqual(anchors['cf_j_thigh00_L'],'左足D')
        self.assertEqual(mapping['左親指０'],'cf_j_thumb01_L')
        self.assertEqual(mapping['右人指１'],'cf_j_index01_R')

    def test_english_metadata_only_and_original_priority(self):
        mapping,_,_=map_bones([bone('joint001',english='Thigh_R'),
                              bone('joint002',original='左腕',english='RightArm')])
        self.assertEqual(mapping['joint001'],'cf_j_thigh00_R')
        self.assertEqual(mapping['joint002'],'cf_j_arm00_L')

    def test_controls_offsets_and_twists_are_not_anatomical_anchors(self):
        names=('Arm_L_Handle','Wrist_R_IK','Eye_bottom_01_L','Ankle_offset_L',
               'ShoulderRoll_L','ArmRoll_L','Sp_Hi_Tail0_B_00')
        mapping,_,_=map_bones([bone(n) for n in names])
        self.assertEqual(mapping,{})

    def test_manual_override_and_explicit_disable_preserved(self):
        mapping,_,_=map_bones(english_rig(),{'Spine':'cf_j_spine03','Arm_L':''})
        self.assertEqual(mapping['Spine'],'cf_j_spine03')
        self.assertNotIn('Arm_L',mapping)

    def test_hips_pelvis_inference_requires_leg_ancestry(self):
        rig=[bone('Hips'),bone('Spine','Hips'),bone('Chest','Spine'),
             bone('Thigh_L','Hips'),bone('Thigh_R','Hips')]
        self.assertEqual(map_bones(rig)[0]['Hips'],'cf_j_waist01')
        rig[-1]['parent']=None
        self.assertEqual(map_bones(rig)[0]['Hips'],'cf_j_hips')
        rig.append(bone('下半身','Hips'))
        self.assertEqual(map_bones(rig)[0]['Hips'],'cf_j_hips')

    def test_unrelated_waist_does_not_change_spine(self):
        rig=[bone('Hip'),bone('Waist'),bone('Spine','Hip'),bone('Chest','Spine')]
        self.assertEqual(map_bones(rig)[0]['Spine'],'cf_j_spine01')


if __name__=='__main__':unittest.main()

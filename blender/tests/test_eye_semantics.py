import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from source_semantics import eye_mapping


def bone(name,parent='Head',original='',english=''):
    return dict(name=name,parent=parent,original=original,english=english)


class EyeSemantics(unittest.TestCase):
    def test_copied_english_labels_do_not_override_native_eye_names(self):
        bones=[bone('Head',None)]
        for s,jp,en in [('L','左','LeftEye'),('R','右','RightEye')]:
            bones.extend([bone('目.'+s,original=jp+'目',english=en),
                          bone('目lim.'+s,original=jp+'目lim',english=en),
                          bone('目limIK親.'+s,original=jp+'目limIK親',english=en),
                          bone('目limIK.'+s,'目limIK親.'+s,english=en),
                          bone('highlight.'+s,'目.'+s)])
        roots,groups,issues=eye_mapping(bones)
        self.assertEqual(roots,{0:'目.L',1:'目.R'})
        self.assertEqual(issues,[])
        self.assertEqual(groups,{'目.L':0,'highlight.L':0,'目.R':1,'highlight.R':1})

    def test_original_names_survive_arbitrary_blender_renaming(self):
        roots,_,issues=eye_mapping([bone('A',original='左目',english='LeftEye'),
                                   bone('B',english='LeftEye'),bone('C',original='右目')])
        self.assertEqual(roots,{0:'A',1:'C'});self.assertEqual(issues,[])

    def test_english_only_rigs_remain_supported(self):
        roots,_,issues=eye_mapping([bone('A',english='LeftEye'),bone('B',english='RightEye')])
        self.assertEqual(roots,{0:'A',1:'B'});self.assertEqual(issues,[])

    def test_numbered_eye_descendants_stay_in_same_group(self):
        roots,groups,issues=eye_mapping([bone('Eye_L'),bone('Eye_L_01','Eye_L'),bone('Eye_R')])
        self.assertEqual(roots,{0:'Eye_L',1:'Eye_R'})
        self.assertEqual(groups['Eye_L_01'],0);self.assertEqual(issues,[])

    def test_two_equally_explicit_roots_still_rejected(self):
        roots,_,issues=eye_mapping([bone('Eye_L'),bone('LeftEye'),bone('Eye_R')])
        self.assertNotIn(0,roots);self.assertEqual(len(issues),1)

    def test_ambiguous_english_fallback_is_not_arbitrarily_selected(self):
        roots,_,issues=eye_mapping([bone('A',english='LeftEye'),bone('B',english='LeftEye'),bone('Eye_R')])
        self.assertNotIn(0,roots);self.assertEqual(len(issues),1)

    def test_conflicting_left_right_metadata_is_rejected(self):
        roots,_,issues=eye_mapping([bone('Eye_L',english='RightEye'),bone('Eye_R')])
        self.assertNotIn(0,roots);self.assertEqual(len(issues),1)


if __name__=='__main__':unittest.main()

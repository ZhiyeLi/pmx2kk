import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'))
from bone_binding import solve,validate,normalized,preflight_issues,SPECS
from core import map_bones
from source_semantics import eye_mapping

def bone(name,parent=None,**kw):return dict(name=name,parent=parent,**kw)

class IncrementalBinding(unittest.TestCase):
    def test_neck_on_parallel_deform_torso(self):
        bones=self.split_arm_rig()
        bones += [bone('torso_deform_a','cf_j_spine01'),bone('torso_deform_b','torso_deform_a'),bone('neck_offset','torso_deform_b')]
        next(b for b in bones if b['name']=='cf_j_neck')['parent']='neck_offset'
        for selected in ({},{'cf_j_neck':'cf_j_neck'}):
            result=solve(bones,selected)
            self.assertTrue(result['complete'],result['errors'])
            self.assertEqual(result['bindings']['cf_j_head'],'cf_j_head')
            self.assertEqual(result['bindings']['eye_L'],'左目')

    def test_parallel_neck_keeps_anatomical_guards(self):
        for parent in ('cf_j_arm00_L','cf_j_thigh00_R','unrelated'):
            bones=self.split_arm_rig();assigned=solve(bones)['bindings']
            bones.append(bone('unrelated'))
            next(b for b in bones if b['name']=='cf_j_neck')['parent']=parent
            self.assertIn('cf_j_neck',validate(bones,assigned))
        bones=self.split_arm_rig();assigned=solve(bones)['bindings']
        next(b for b in bones if b['name']=='cf_j_spine03')['parent']='cf_j_neck'
        self.assertIn('cf_j_neck',validate(bones,assigned))

    def split_arm_rig(self):
        # Generic source topology: chest/shoulder and upper arm are siblings.
        bones=[bone(t,s['parent']) for t,s in SPECS.items() if not t.startswith('eye_')]
        for b in bones:
            if b['name'].startswith('cf_j_shoulder_'):b['parent']='cf_j_spine03'
            if b['name']=='cf_j_spine03':b['parent']='cf_j_spine02'
        bones += [bone('左目','cf_j_head'),bone('右目','cf_j_head')]
        return bones

    def test_split_torso_arm_branches_auto_and_manual(self):
        bones=self.split_arm_rig()
        automatic=solve(bones)
        self.assertTrue(automatic['complete'],automatic['errors'])
        self.assertEqual(len(automatic['bindings']),len(SPECS))
        # A user fixes ONLY the arms, then Continue must infer the chest,
        # shoulders, forearms and fingers; arm branches cannot constrain chest.
        selected={t:t for t in ('cf_j_arm00_L','cf_j_arm00_R')}
        manual=solve(bones,selected)
        self.assertTrue(manual['complete'],manual['errors'])
        self.assertEqual(manual['bindings'],automatic['bindings'])

    def test_split_branch_does_not_allow_wrong_limbs_or_reversed_shoulder(self):
        for source,parent,target in [('cf_j_arm00_L','cf_j_thigh00_L','cf_j_arm00_L'),
                                     ('cf_j_hand_L','cf_j_forearm01_R','cf_j_hand_L'),
                                     ('cf_j_shoulder_L','cf_j_arm00_L','cf_j_shoulder_L')]:
            bones=self.split_arm_rig()
            assignments=solve(bones)['bindings']
            next(b for b in bones if b['name']==source)['parent']=parent
            self.assertIn(target,validate(bones,assignments))

    def test_normalization(self):
        for name in ('mixamorig:LeftUpperArm','upper_arm.L','DEF-upper_arm.L','Ｂｉｐ０１ Ｌ UpperArm'):
            self.assertEqual(normalized(name),'leftupperarm')
        self.assertEqual(normalized('R_Index_01'),normalized('index1.R'))

    def test_namespace_spine_and_fingers(self):
        names=['Hips','Spine','Spine1','Spine2','Neck','Head'];bones=[];parent=None
        for n in names:
            n='mixamorig:'+n;bones.append(bone(n,parent));parent=n
        bones += [bone('mixamorig:LeftEye',parent),bone('mixamorig:RightEye',parent)]
        r=solve(bones)['bindings']
        self.assertEqual(r['cf_j_waist01'],'mixamorig:Hips')
        self.assertEqual(r['cf_j_spine01'],'mixamorig:Spine')
        self.assertEqual(r['cf_j_spine02'],'mixamorig:Spine1')
        self.assertEqual(r['cf_j_spine03'],'mixamorig:Spine2')

    def test_fix_ancestor_then_continue_fills_descendants(self):
        bones=[bone('Chest'),bone('Neck','Chest'),bone('custom A','Neck'),bone('custom B','Neck'),
               bone('a_left','custom A',english='LeftEye'),bone('a_right','custom A',english='RightEye'),
               bone('b_left','custom B',english='LeftEye'),bone('b_right','custom B',english='RightEye')]
        # Both head names equally plausible; we must not choose by lexical order.
        for b in bones:
            if b['name'].startswith('custom'):b['english']='Head'
        first=solve(bones)
        self.assertNotIn('cf_j_head',first['bindings'])
        first['bindings']['cf_j_head']='custom A'
        second=solve(bones,first['bindings'])
        self.assertEqual(second['bindings']['cf_j_head'],'custom A')
        self.assertEqual(second['bindings']['eye_L'],'a_left')
        self.assertEqual(second['bindings']['eye_R'],'a_right')

    def test_invalid_manual_assignment_not_silently_replaced(self):
        bones=[bone('Neck'),bone('Head','Neck'),bone('other')]
        for choice in ('other','deleted'):
            r=solve(bones,{'cf_j_neck':'Neck','cf_j_head':choice})
            self.assertEqual(r['bindings']['cf_j_head'],choice)
            self.assertIn('cf_j_head',r['errors'])

    def test_duplicate_and_wrong_branch(self):
        bones=[bone('Head'),bone('LeftEye','Head'),bone('RightEye','Head')]
        r=validate(bones,{'cf_j_head':'Head','eye_L':'LeftEye','eye_R':'LeftEye'})
        self.assertIn('eye_L',r);self.assertIn('eye_R',r)
        self.assertNotIn('cf_j_head',r)

    def test_mmd_control_toe_and_deform_ankle(self):
        bones=[bone('足.L'),bone('ひざ.L','足.L'),bone('足首.L','ひざ.L'),bone('つま先.L','足首.L'),
               bone('足D.L'),bone('ひざD.L','足D.L'),bone('足首D.L','ひざD.L'),bone('足先EX.L','足首D.L')]
        r=solve(bones)
        self.assertEqual(r['bindings']['cf_j_foot_L'],'足首D.L')
        self.assertEqual(r['bindings']['cf_j_toes_L'],'つま先.L')
        self.assertNotIn('cf_j_toes_L',r['errors'])

    def test_explicit_landmark_wins_over_deform_and_follow_bones(self):
        bones=[bone('足.L',binding_anchor='cf_j_thigh00_L'),bone('足D.L'),bone('cloth')]
        mapping,anchors,_=map_bones(bones,{'cloth':'cf_j_thigh00_L'})
        self.assertEqual(anchors['cf_j_thigh00_L'],'足.L')
        self.assertEqual(mapping['cloth'],'cf_j_thigh00_L')

    def test_explicit_eyes_reach_shared_engine(self):
        bones=[bone('Head'),bone('pupilA','Head',binding_anchor='eye_L'),bone('pupilB','Head',binding_anchor='eye_R'),
               bone('lim','Head',english='LeftEye'),bone('shine','pupilA')]
        roots,groups,errors=eye_mapping(bones)
        self.assertEqual(roots,{0:'pupilA',1:'pupilB'});self.assertFalse(errors);self.assertEqual(groups['shine'],0)

    def test_only_recoverable_preflight_errors_return_to_dialog(self):
        error={'code':'UNMAPPED_SKIN','bones':['cloth'],'detail':'unmapped'}
        self.assertEqual(preflight_issues({},dict(errors=[error]))[0]['source'],'cloth')
        self.assertFalse(preflight_issues({},dict(errors=[error,dict(code='TEXTURE',detail='missing')])))
        self.assertFalse(preflight_issues({},dict(errors=[dict(error,bones=['无骨骼权重'])])))

if __name__=='__main__':unittest.main()

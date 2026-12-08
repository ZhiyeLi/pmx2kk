import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pmx2kk_export/engine'))
from core import map_bones


def rig(scale=1):
    bones = []
    def bone(name, parent, head, tail, driver=None):
        b = dict(name=name, parent=parent, head=[x*scale for x in head], tail=[x*scale for x in tail])
        if driver:
            b['mmd_grant'] = dict(bone=driver, rotation=True, location=False, influence=1.)
        bones.append(b)
    bone('下半身', None, [0,0,1], [0,0,1.2])
    for side, x in [('L', .1), ('R', -.1)]:
        bone('足.'+side, '下半身', [x,0,.9], [x,0,.5])
        bone('ひざ.'+side, '足.'+side, [x,0,.5], [x,0,.1])
        bone('足首.'+side, 'ひざ.'+side, [x,0,.1], [x,-.1,0])
        # Deliberately arbitrary names. Knee and ankle are a parallel chain;
        # the deform thigh has an extra parent, like many MMD corrective rigs.
        bone('extra-'+side, '下半身', [x,0,.95], [x,0,1])
        bone('skin-a-'+side, 'extra-'+side, [x,0,.9], [x,0,.5], '足.'+side)
        bone('skin-b-'+side, '足.'+side, [x,.02,.5], [x,0,.1], 'ひざ.'+side)
        bone('skin-c-'+side, 'skin-b-'+side, [x,0,.1], [x,-.1,0], '足首.'+side)
    return bones


class DeformBoneTests(unittest.TestCase):
    def test_parallel_skin_chain_maps_to_the_joint_not_its_parent(self):
        for scale in (.01, 1, 100):
            bones=rig(scale)
            before,old_anchors,_=map_bones([{k:v for k,v in b.items() if k!='mmd_grant'} for b in bones])
            followers={}
            mapping,anchors,_=map_bones(list(reversed(bones)),deform_sources=followers)
            for side in ('L','R'):
                for suffix,joint,driver in [('a','thigh00','足'),('b','leg01','ひざ'),('c','foot','足首')]:
                    name='skin-'+suffix+'-'+side;target='cf_j_'+joint+'_'+side
                    self.assertNotIn(name,before)
                    self.assertEqual(mapping[name],target)
                    self.assertEqual(followers[name],driver+'.'+side)
                    self.assertEqual(anchors[target],old_anchors[target])
            self.assertEqual(len(followers),6)

    def test_manual_exclusion_and_follow_assignment_take_precedence(self):
        followers={}
        mapping,_,_=map_bones(rig(),{'skin-a-L':'','skin-b-L':'cf_j_thigh00_L'},deform_sources=followers)
        self.assertNotIn('skin-a-L',mapping)
        self.assertEqual(mapping['skin-b-L'],'cf_j_thigh00_L')
        self.assertNotIn('skin-b-L',followers)
        self.assertNotIn('skin-c-L',followers)  # Mismatched parent is no longer safe.

    def test_fractional_reverse_translation_only_and_invalid_grants_are_not_collapsed(self):
        for influence in (.5, -1, 0, float('nan')):
            bones=rig();bones[5]['mmd_grant']['influence']=influence
            self.assertNotIn('skin-a-L',map_bones(bones)[0])
        bones=rig();bones[5]['mmd_grant']['rotation']=False;bones[5]['mmd_grant']['location']=True
        self.assertNotIn('skin-a-L',map_bones(bones)[0])

    def test_distant_accessory_wrong_side_and_wrong_parent_are_not_collapsed(self):
        for change in ('distant','wrong_side','wrong_parent','zero_length','missing_geometry'):
            bones=rig();b=bones[5]
            if change=='distant':b['head'][0]+=1
            if change=='wrong_side':b['mmd_grant']['bone']='足.R'
            if change=='wrong_parent':b['parent']='足首.L'
            if change=='zero_length':bones[1]['tail']=bones[1]['head'][:]
            if change=='missing_geometry':b.pop('head')
            self.assertNotIn('skin-a-L',map_bones(bones)[0],change)

    def test_grant_cycles_and_missing_drivers_terminate_without_guessing(self):
        bones=rig();bones[5]['mmd_grant']['bone']='skin-b-L';bones[6]['mmd_grant']['bone']='skin-a-L'
        mapping=map_bones(bones)[0]
        self.assertNotIn('skin-a-L',mapping);self.assertNotIn('skin-b-L',mapping)
        bones=rig();bones[5]['mmd_grant']['bone']='deleted'
        self.assertNotIn('skin-a-L',map_bones(bones)[0])

    def test_cycle_through_an_already_named_control_is_not_accepted(self):
        bones=rig();bones[1]['mmd_grant']=dict(bone='skin-a-L',rotation=True,influence=1.)
        self.assertNotIn('skin-a-L',map_bones(bones)[0])

    def test_old_rigs_and_existing_d_aliases_keep_their_mapping(self):
        bones=rig();bones[5]['name']='足D.L';bones[5]['original']='左足D'
        followers={};mapping,anchors,_=map_bones(bones,deform_sources=followers)
        self.assertEqual(mapping['足D.L'],'cf_j_thigh00_L')
        self.assertEqual(anchors['cf_j_thigh00_L'],'足D.L')
        self.assertNotIn('足D.L',followers)


if __name__=='__main__':unittest.main()

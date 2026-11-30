"""Independent topology fixtures for safe control-weight cleanup and refusal."""
import copy
import importlib.util
import sys
import unittest
from pathlib import Path

ENGINE=Path(__file__).resolve().parents[1]/'pmx2kk_export/engine'
sys.path.insert(0,str(ENGINE))
spec=importlib.util.spec_from_file_location('skin_weight_kernel',ENGINE/'skin_weights.py')
kernel=importlib.util.module_from_spec(spec);spec.loader.exec_module(kernel)


class SkinWeights(unittest.TestCase):
    def setUp(self):
        self.bones=[dict(name=n,original=n,parent=p) for n,p in [
            ('全ての親',None),('センター','全ての親'),('グルーブ','センター'),
            ('waist','グルーブ'),('spine','waist'),('chest','spine'),('head','chest'),('prop',None)]]
        self.mapping=dict(waist='cf_j_waist01',spine='cf_j_spine01',chest='cf_j_spine03',head='cf_j_head')
        self.weights=[[('chest',.98),('全ての親',.01),('センター',.01)],[('chest',1.)],[('chest',1.)]]
        self.triangles=[(0,1,2)]

    def run_repair(self,overrides=None):
        original=copy.deepcopy(self.weights)
        output,audit=kernel.repair(self.bones,self.mapping,self.weights,self.triangles,overrides)
        self.assertEqual(self.weights,original,'kernel mutated source data')
        return output,audit

    def test_repair_normalizes_and_keeps_donor_ratios(self):
        self.weights[0]=[('chest',.88),('spine',.1),('全ての親',.02)]
        rows,audit=self.run_repair()
        self.assertEqual(audit['changed_vertices'],1)
        self.assertEqual(rows[1:],self.weights[1:])
        self.assertAlmostEqual(sum(w for _,w in rows[0]),1)
        self.assertAlmostEqual(rows[0][0][1]/rows[0][1][1],8.8)
        self.assertEqual(audit['changes'][0]['support'],[1,2])

    def test_large_control_weights_remain_blocked(self):
        self.weights[0]=[('chest',.96),('センター',.04)]
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights)
        self.assertEqual(audit['rejected'][0]['reason'],'control_weight_exceeds_budget')

    def test_unknown_prop_cannot_be_silently_discarded(self):
        self.weights[0]=[('chest',.98),('prop',.01),('センター',.01)]
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights)
        self.assertEqual(audit['rejected'][0]['reason'],'other_unmapped_bone')

    def test_name_without_global_ancestry_is_insufficient(self):
        self.bones[1]['parent']='head'
        self.bones[2]['parent']=None
        self.weights[0]=[('chest',.98),('センター',.02)]
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights)
        self.assertNotIn('センター',audit['recognized_controls'])

    def test_explicit_exclusion_is_respected(self):
        rows,audit=self.run_repair({'全ての親':''})
        self.assertEqual(rows,self.weights);self.assertEqual(audit['changed_vertices'],0)

    def test_explicit_mapping_is_preserved(self):
        self.mapping['全ての親']='cf_j_root';self.mapping['センター']='cf_j_root'
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights);self.assertEqual(audit['changed_vertices'],0)

    def test_no_neighborhood_evidence_means_no_repair(self):
        self.triangles=[]
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights)
        self.assertEqual(audit['rejected'][0]['reason'],'insufficient_clean_neighbors')

    def test_ambiguous_joint_weights_remain_unchanged(self):
        self.weights[0]=[('chest',.49),('spine',.49),('センター',.02)]
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights)
        self.assertEqual(audit['rejected'][0]['reason'],'ambiguous_deform_target')

    def test_small_patch_uses_original_clean_boundary(self):
        self.weights=[[('chest',.98),('センター',.02)],[('chest',.99),('グルーブ',.01)],
                      [('chest',1.)],[('chest',1.)]]
        self.triangles=[(0,1,2),(1,2,3)]
        rows,audit=self.run_repair();self.assertEqual(audit['changed_vertices'],2)
        for item in audit['changes']:self.assertEqual(item['support'],[2,3])

    def test_dirty_patch_cannot_bootstrap_its_own_support(self):
        self.weights=[self.weights[0]]*3
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights);self.assertEqual(audit['changed_vertices'],0)

    def test_clean_rows_unchanged(self):
        self.weights=[[('chest',.75),('spine',.25)],[('head',1.)],[('spine',1.)]]
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights);self.assertEqual(audit['changed_vertices'],0)

    def test_cyclic_hierarchy_terminates(self):
        self.bones[0]['parent']='グルーブ'
        rows,audit=self.run_repair();self.assertEqual(rows,self.weights);self.assertEqual(audit['recognized_controls'],[])

    def test_error_contains_material_bones_and_count(self):
        from preflight import validate_report
        report=dict(bones=[],materials=[dict(id='7',name='Jacket',role='BODY',unmapped_vertices=4,
                    unresolved_bones={'custom-control':4},max_unmapped_weight=.2)])
        result=validate_report(report,dict(materials={'7':'BODY'},settings={}))
        error=next(e for e in result['errors'] if e['code']=='UNMAPPED_SKIN')
        self.assertEqual(error['vertices'],4)
        for text in ('Jacket','custom-control','20.000%'):self.assertIn(text,error['detail'])


if __name__=='__main__':unittest.main()

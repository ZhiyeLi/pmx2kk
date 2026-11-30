"""Compile measurements from this KK installation; never reuse author caches."""
import json,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'engine'))
from core import read_json,write_json,fingerprint
from body_response import DenseBodyModel
from face_rig import read_rig
from source_tongue import read_native

def finalize(game,workspace,sb3):
    game=Path(game).resolve();workspace=Path(workspace).resolve();root=workspace/'measurements'
    if not (root/'complete.txt').is_file():raise ValueError('Calibration has not completed')
    baseline=root/'body-baseline';dense=root/'body-response'
    model=DenseBodyModel(dense,baseline)
    state=read_json(baseline/'base.json');restored=read_json(baseline/'restored.json')
    import numpy as np
    by_name={x['name']:x for x in restored['bones']}
    relevant=set(int(i) for i in model.body_bones)
    for i in list(relevant):
        while model.parent[i]>=0:
            i=int(model.parent[i]);relevant.add(i)
    relevant_names={model.names[i] for i in relevant}
    # Camera markers and face/tongue animation are not the body response domain.
    error=max(float(abs(np.array(x['matrix'])-by_name[x['name']]['matrix']).max()) for x in state['bones'] if x['name'] in relevant_names)
    if error>.002:raise ValueError('Native calibration failed to return to neutral pose: '+str(error))
    neutral=model.mesh(np.full(model.count,.5))
    assert np.isfinite(neutral).all()
    head_names,*_=read_rig(root/'face-rig/base.rig')
    assert all(n in head_names for n in ('cf_J_Eye_tx_L','cf_J_Eye_tx_R','cf_J_Eye_txdam_L','cf_J_Eye_txdam_R'))
    tongue=read_native(root/'mouth/native-mouth.bin')
    assert len(tongue['vertices']) and tongue['shapes']
    snapshot=model.snapshot(np.full(model.count,.5),{})
    bind=root/'bind.json';write_json(bind,dict(bind_matrices={n:snapshot['bones'][i]['matrix'] for i,n in enumerate(model.names)}))
    # Native-source-head mode needs body samples, neutral head rig and mouth channels;
    # the legacy native-face fitting datasets are not inputs to the Blender exporter.
    artifacts=[baseline/'response.npz',baseline/'response.json',dense/'trs-response.npz',root/'face-rig/base.rig',root/'mouth/native-mouth.bin',bind]
    dependencies=['abdata/chara/oo_base.unity3d','abdata/chara/bo_head_00.unity3d','Koikatu_Data/Managed/Assembly-CSharp.dll','CharaStudio_Data/Managed/Assembly-CSharp.dll']
    env=dict(schema=1,scope='target KK SOURCE-head export; generated on this installation',game=str(game),body_baseline=str(baseline),body_response=str(dense),face_rig=str(root/'face-rig'),native_mouth=str(root/'mouth/native-mouth.bin'),bind=str(bind),dependencies=[dict(path=p,sha256=fingerprint(game/p)) for p in dependencies],calibration_artifacts=[dict(path=str(p),sha256=fingerprint(p)) for p in artifacts])
    write_json(root/'environment.json',env)
    config=dict(game=str(game),sb3=str(Path(sb3).resolve()),shader_template=str(workspace/'material-template.unity3d'),base_card=str(root/'base-female.png'),fit_environment=str(root/'environment.json'))
    write_json(workspace/'environment.json',config)
    write_json(workspace/'verification.json',dict(neutral_restore_error=error,body_parameters=model.count,body_bones=len(model.names),head_bones=len(head_names),source='fresh local game measurements'))
    return config

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:];finalize(*args)

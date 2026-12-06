using System;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
namespace PMX2KK {
 [Serializable] public class Matrix35 {public float[] values;public string name;}
 [Serializable] public class Change35 {public int index;public float[] position,normal;}
 [Serializable] public class Added35 {public float[] position,normal;public int[] bones;public float[] weights;public int uvA,uvB;public float uvT;}
 [Serializable] public class MorphAnchor36 {public int index;public float[] position;public int[] bones;public float[] weights;public float weight;}
 [Serializable] public class Body35 {public bool rebased;public float[] rest_vertices;public Matrix35[] rest_skin;public int[] kept_triangles;public MorphAnchor36[] morph_anchors;public int vertex_count;public Change35[] changes;public Added35[] added;public int[] triangles;public string[] bones;public Matrix35[] bindposes;public float[] body_mask;public float seam_y,lower,upper,width;}
 [Serializable] public class Sample35 {public float[] position;public string[] bones;public float[] weights;public string[] replaced_bones;public float[] replaced_weights;public float weight;}
 [Serializable] public class Node35 {public string key,parent,anchor,space;public float[] position,@fixed,tail;public float radius;public float bend_limit=-1;}
 [Serializable] public class Part35 {public string kind;public Sample35[] vertices;public int mesh_vertices;}
 [Serializable] public class Link41 {public string a,b;}
 [Serializable] public class Physics35 {public bool enabled;public Node35[] nodes;public Part35[] parts;public Link41[] links;}
 [Serializable] public class SkinColor38 {public bool enabled;public int[] slots;}
 [Serializable] public class Config35 {public bool preserveSourceHead;public RestModifier39[] restModifiers;public SkinColor38 skinColor;public int schema;public Body35 body;public Physics35 physics;public Sample35[] headSamples;public Matrix35[] neutral;}
 [DefaultExecutionOrder(10000)]
 public class Integration35:MonoBehaviour {
  public bool Ready,Failed;public string Status="waiting";public int DynamicChains,CollisionShapes,AdjustedCollisionShapes,RejectedCollisionShapes,PhysicsVertices,BodyAddedVertices,CollarMorphs;CollarMorph35 collarMorph;public float MaximumNeutralRebindError;public string ColorReport="";
  ChaControl cc;Mesh watchedFace,watchedBody;GameObject watchedClothes,watchedHair;bool busy;float next;
  public SkinColorProof38 SkinColorProof;NativeMotion39 nativeMotion;public int NativePhysicsBones,NativeGazeBones,StableScaleBones;
  public Config35 Config;public SkinnedMeshRenderer Body,Face;
  public ContactSkin41 Contacts;public int ContactMeshes;
  ClothCoupling41 cloth;public int ClothLinks,SourcePhysicsGroups,SharedSourceBones;
  public int NativePhysicsResets;
  public int PhysicsWakeups;
  public int SourcePhysicsUpdates;int secondaryFrame=-1;
  public float SourcePhysicsBlend=1,SourcePhysicsMaximumStrain=1;
  readonly List<UnityEngine.Object> allocated=new List<UnityEngine.Object>();
  readonly List<Restore35> restore=new List<Restore35>();
  readonly List<GameObject> roots=new List<GameObject>();
  Dictionary<string,Transform> native;Dictionary<string,Matrix4x4> neutral;
  class Restore35 {public SkinnedMeshRenderer renderer;public Mesh mesh;public Transform[] bones;public Material[] materials;public Mesh patchedMesh;public Transform rootBone;}
  public T Own<T>(T obj) where T:UnityEngine.Object {allocated.Add(obj);return obj;}
  public static Vector3 V(float[] a){return new Vector3(a[0],a[1],a[2]);}
  public static Matrix4x4 M(float[] a){var m=new Matrix4x4();for(int i=0;i<16;i++)m[i/4,i%4]=a[i];return m;}
  void Awake(){cc=GetComponent<ChaControl>();}
  void OnEnable(){Camera.onPreCull+=BeforeCamera;}
  void OnDisable(){Camera.onPreCull-=BeforeCamera;}
  void BeforeCamera(Camera camera){if(!Ready||cloth==null||secondaryFrame==Time.frameCount)return;secondaryFrame=Time.frameCount;cloth.Update();SourcePhysicsUpdates++;SourcePhysicsBlend=cloth.Blend;SourcePhysicsMaximumStrain=cloth.MaximumStrain;}
  void Update(){
   if(!cc.loadEnd||Time.unscaledTime<next||busy)return;next=Time.unscaledTime+.5f;
   var f=cc.rendFace as SkinnedMeshRenderer;var mesh=f==null?null:f.sharedMesh;
   if(mesh==null||!mesh.name.StartsWith("PMX2KK_SourceHead_035__")&&!mesh.name.StartsWith("PMX2KK_SourceHead_036__")){if(watchedFace!=null)Cleanup();return;}
   var b=cc.GetComponentsInChildren<SkinnedMeshRenderer>(true).FirstOrDefault(r=>r.name=="o_body_a");
   var clothes=cc.objClothes!=null&&cc.objClothes.Length>0?cc.objClothes[0]:null;
   var hair=cc.objHair!=null&&cc.objHair.Length>1?cc.objHair[1]:null;
   if(mesh==watchedFace&&b!=null&&b.sharedMesh==watchedBody&&clothes==watchedClothes&&hair==watchedHair)return;
   Cleanup();Face=f;Body=b;watchedFace=mesh;watchedBody=b==null?null:b.sharedMesh;watchedClothes=clothes;watchedHair=hair;busy=true;StartCoroutine(Setup());
  }
  IEnumerator Setup(){
   for(int i=0;i<25;i++)yield return null;
   try{if(Face==null||Face.sharedMesh!=watchedFace||Body==null)throw new Exception("Character replaced during integration");SetupNow();Ready=true;if(nativeMotion!=null)nativeMotion.Initialize();Status="ready";}
   catch(Exception ex){var face=watchedFace;var clothes=watchedClothes;var hair=watchedHair;Cleanup();watchedFace=face;watchedClothes=clothes;watchedHair=hair;watchedBody=Body==null?null:Body.sharedMesh;Failed=true;Status=ex.ToString();Debug.LogError("PMX2KK 0.3.5 integration rolled back: "+ex);}
   watchedBody=Body==null?null:Body.sharedMesh;busy=false;
  }
  void Remember(SkinnedMeshRenderer r){if(!restore.Any(x=>x.renderer==r))restore.Add(new Restore35{renderer=r,mesh=r.sharedMesh,bones=r.bones,materials=r.sharedMaterials,rootBone=r.rootBone});}
  public Material ColoredBodyMaterial,ColoredCollarMaterial;public Texture ColoredBodyTexture,ColoredCollarTexture;
  void RefreshSkin(Material material,Texture texture,bool collar){if(material==null||texture==null||cc.customMatBody==null)return;material.CopyPropertiesFromMaterial(cc.customMatBody);material.mainTexture=texture;if(Config.schema==1||collar){material.SetFloat("_linewidthG",0);material.DisableKeyword("_OUTLINE_ON");}if(collar){material.SetTexture("_NormalMap",null);material.SetTexture("_NormalMapDetail",null);if(Config.schema==1)material.SetTexture("_AlphaMask",Texture2D.whiteTexture);material.SetTexture("_LineMask",Texture2D.blackTexture);material.SetFloat("_linetexon",0);material.DisableKeyword("_LINETEXON_ON");}}
  public void ApplyRestScales(){if(Ready&&nativeMotion!=null)nativeMotion.ApplyScales();}
  void LateUpdate(){if(Ready){if(Contacts!=null)Contacts.Refresh();if(nativeMotion!=null)nativeMotion.ApplyScales();RefreshSkin(ColoredBodyMaterial,ColoredBodyTexture,false);RefreshSkin(ColoredCollarMaterial,ColoredCollarTexture,true);if(collarMorph!=null)collarMorph.Update();}}
  void SetupNow(){
   string key=Face.sharedMesh.name.Substring("PMX2KK_SourceHead_035__".Length).Split(' ')[0];
   var operation=AssetBundleManager.LoadAsset("chara/pmx2kk/"+key+"/face.unity3d",Face.sharedMesh.name.StartsWith("PMX2KK_SourceHead_036__")?"pmx2kk_runtime036":"pmx2kk_runtime035",typeof(TextAsset),null);
   var asset=operation==null?null:operation.GetAsset<TextAsset>();if(asset==null)throw new Exception("Embedded runtime descriptor missing");
   LitJson.JsonMapper.RegisterImporter<double,float>(x=>(float)x);LitJson.JsonMapper.RegisterImporter<int,float>(x=>(float)x);var reader=new LitJson.JsonReader(asset.text);reader.SkipNonMembers=true;Config=LitJson.JsonMapper.ToObject<Config35>(reader);if(Config==null||(Config.schema!=1&&Config.schema!=2))throw new Exception("Runtime descriptor schema mismatch");
   ValidateBody();
   native=cc.objBodyBone.GetComponentsInChildren<Transform>(true).GroupBy(x=>x.name).ToDictionary(g=>g.Key,g=>g.First());neutral=Config.neutral.ToDictionary(r=>r.name,r=>M(r.values));
   nativeMotion=new NativeMotion39(this,cc);nativeMotion.ApplyScales();NativePhysicsBones=nativeMotion.BodyBones;NativeGazeBones=nativeMotion.EyeBones;StableScaleBones=nativeMotion.ScaleBones;
    if(Config.body.rebased)Contacts=new ContactSkin41(this,Body.sharedMesh);
    ApplyBody();Remember(Face);
    if(Config.preserveSourceHead){ColorReport="Authored head textures preserved; no neck patch or gradient";SkinColorProof=new SkinColorProof38{enabled=false,applied=false,linearGain=Vector3.one,requestedGain=Vector3.one,exposureScale=1,method=ColorReport};}
    else{collarMorph=new CollarMorph35(this);ColorReport=SeamColor35.Apply(this,cc);}
    if(Contacts!=null&&cc.objHitBody!=null)foreach(var h in cc.objHitBody.GetComponentsInChildren<SkinnedCollisionHelper>(true))Contacts.Apply(h);
   if(Config.schema==2)AlignHair36(key);
   if(Config.physics.enabled)ApplyPhysics(key);
  }
  void AlignHair36(string key){
   // Exported hair coordinates use cf_s_head, not the template's fitted hair basis.
   // Measure the relative bind; do not encode template scale or actor corrections.
   foreach(var r in cc.objHair.Where(o=>o!=null).SelectMany(o=>o.GetComponentsInChildren<SkinnedMeshRenderer>(true)).Where(r=>r.sharedMesh!=null&&r.sharedMesh.name.StartsWith("PMX2KK_hair036__"+key))){
    Remember(r);var mesh=Own(UnityEngine.Object.Instantiate(r.sharedMesh));var binds=mesh.bindposes;
    for(int i=0;i<r.bones.Length;i++)if(r.bones[i].name=="cf_J_hairF_top")binds[i]=r.bones[i].worldToLocalMatrix*native["cf_s_head"].localToWorldMatrix;
    mesh.bindposes=binds;AssignSkin(r,mesh,r.bones);restore.First(x=>x.renderer==r).patchedMesh=mesh;
   }
  }
  void ValidateBody(){
   var d=Config.body;var mesh=Body==null?null:Body.sharedMesh;
   if(d==null||mesh==null)throw new Exception("PMX2KK body calibration or renderer missing");
   if(mesh.vertexCount!=d.vertex_count||mesh.blendShapeCount!=0)throw new Exception("PMX2KK body topology mismatch: calibrated="+d.vertex_count+", loaded="+mesh.vertexCount+", blendShapes="+mesh.blendShapeCount+", mesh="+mesh.name+", Unity="+Application.unityVersion+". Use the original body matching the export calibration; KK to KKS card conversion does not convert the fitted body mesh. Check body replacement / Uncensor Selector mods. No fitted body or motion changes were applied.");
   if(Body.bones.Any(b=>b==null)||!Body.bones.Select(b=>b.name).SequenceEqual(d.bones.Take(Body.bones.Length)))throw new Exception("PMX2KK body bone order differs from export calibration; restore the calibrated body before loading this character");
   if(d.rebased&&(d.rest_vertices==null||d.rest_vertices.Length!=d.vertex_count*3||d.rest_skin==null||d.rest_skin.Length<mesh.bindposes.Length))throw new Exception("PMX2KK body calibration arrays are incomplete");
  }
  void ApplyBody(){
   var d=Config.body;var old=Body.sharedMesh;if(old.vertexCount!=d.vertex_count||old.blendShapeCount!=0)throw new Exception("Native body topology differs from calibration");
   if(!Body.bones.Select(b=>b.name).SequenceEqual(d.bones.Take(Body.bones.Length)))throw new Exception("Native body skin order differs from calibration");
   Remember(Body);var mesh=Own(UnityEngine.Object.Instantiate(old));mesh.name=Config.schema==2?"PMX2KK_body036":"PMX2KK_body035";var vertices=old.vertices.ToList();if(d.rebased){if(d.rest_vertices==null||d.rest_vertices.Length!=d.vertex_count*3)throw new Exception("Invalid rebased body vertices");for(int i=0;i<vertices.Count;i++)vertices[i]=new Vector3(d.rest_vertices[i*3],d.rest_vertices[i*3+1],d.rest_vertices[i*3+2]);}foreach(var v in d.changes)vertices[v.index]=V(v.position);vertices.AddRange(d.added.Select(v=>V(v.position)));
   var uv=old.uv.ToList();var weights=old.boneWeights.ToList();foreach(var v in d.added){uv.Add(Vector2.Lerp(old.uv[v.uvA],old.uv[v.uvB],v.uvT));weights.Add(BW(v.bones,v.weights));}
   bool patch=d.triangles.Length>0;var triangles=new int[old.subMeshCount+(patch?1:0)][];for(int i=0;i<old.subMeshCount;i++)triangles[i]=Config.schema==2&&i==0?d.kept_triangles:old.GetTriangles(i);if(patch){triangles[old.subMeshCount]=d.triangles;Body.sharedMaterials=Body.sharedMaterials.Concat(new[]{Body.sharedMaterials[0]}).ToArray();}mesh.subMeshCount=triangles.Length;
   mesh.vertices=vertices.ToArray();mesh.uv=uv.ToArray();if(old.uv2.Length==old.vertexCount)mesh.uv2=old.uv2.Concat(d.added.Select(v=>Vector2.Lerp(old.uv2[v.uvA],old.uv2[v.uvB],v.uvT))).ToArray();if(old.tangents.Length==old.vertexCount)mesh.tangents=old.tangents.Concat(d.added.Select(v=>old.tangents[v.uvA])).ToArray();if(old.uv3.Length==old.vertexCount)mesh.uv3=old.uv3.Concat(d.added.Select(v=>Vector2.Lerp(old.uv3[v.uvA],old.uv3[v.uvB],v.uvT))).ToArray();if(old.uv4.Length==old.vertexCount)mesh.uv4=old.uv4.Concat(d.added.Select(v=>Vector2.Lerp(old.uv4[v.uvA],old.uv4[v.uvB],v.uvT))).ToArray();if(old.colors.Length==old.vertexCount)mesh.colors=old.colors.Concat(d.added.Select(v=>Color.Lerp(old.colors[v.uvA],old.colors[v.uvB],v.uvT))).ToArray();mesh.boneWeights=weights.ToArray();mesh.bindposes=Config.schema==2&&!d.rebased?old.bindposes.Concat(d.bindposes.Skip(old.bindposes.Length).Select(r=>M(r.values))).ToArray():d.bindposes.Select(r=>M(r.values)).ToArray();for(int i=0;i<triangles.Length;i++)mesh.SetTriangles(triangles[i],i);
   var oldNormals=old.normals;if(d.rebased){var skin=d.rest_skin.Select(r=>M(r.values)).ToArray();var bw=old.boneWeights;var tangents=mesh.tangents;for(int i=0;i<oldNormals.Length;i++){var mat=Sum(skin,Indices(bw[i]),Weights(bw[i]));oldNormals[i]=mat.MultiplyVector(oldNormals[i]).normalized;if(tangents.Length>i){var t=mat.MultiplyVector(new Vector3(tangents[i].x,tangents[i].y,tangents[i].z)).normalized;tangents[i]=new Vector4(t.x,t.y,t.z,tangents[i].w);}}if(tangents.Length==mesh.vertexCount)mesh.tangents=tangents;}mesh.RecalculateNormals();var normals=mesh.normals;var changed=new HashSet<int>(d.changes.Select(x=>x.index));for(int i=0;i<oldNormals.Length;i++)if(!changed.Contains(i))normals[i]=oldNormals[i];foreach(var change in d.changes)if(change.normal!=null)normals[change.index]=V(change.normal);for(int i=0;i<d.added.Length;i++)if(d.added[i].normal!=null)normals[d.vertex_count+i]=V(d.added[i].normal);mesh.normals=normals;mesh.RecalculateBounds();AssignSkin(Body,mesh,d.bones.Select(n=>native[n]).ToArray());restore.First(x=>x.renderer==Body).patchedMesh=mesh;BodyAddedVertices=d.added.Length;
  }
  void AssignSkin(SkinnedMeshRenderer r,Mesh mesh,Transform[] bones){
   if(bones.Any(b=>b==null)||mesh.bindposes.Length!=bones.Length)throw new Exception("Invalid dynamic skin bone table");foreach(var w in mesh.boneWeights)if(Indices(w).Any(i=>i<0||i>=bones.Length))throw new Exception("Dynamic skin index outside bone table");
   bool visible=r.enabled;r.enabled=false;r.sharedMesh=null;r.bones=bones;r.sharedMesh=mesh;r.enabled=visible;
  }
  static BoneWeight BW(int[] ids,float[] weights){var b=new BoneWeight();for(int i=0;i<ids.Length&&i<4;i++){switch(i){case 0:b.boneIndex0=ids[i];b.weight0=weights[i];break;case 1:b.boneIndex1=ids[i];b.weight1=weights[i];break;case 2:b.boneIndex2=ids[i];b.weight2=weights[i];break;case 3:b.boneIndex3=ids[i];b.weight3=weights[i];break;}}return b;}
  static int[] Indices(BoneWeight b){return new[]{b.boneIndex0,b.boneIndex1,b.boneIndex2,b.boneIndex3};}
  static float[] Weights(BoneWeight b){return new[]{b.weight0,b.weight1,b.weight2,b.weight3};}
  static Matrix4x4 Sum(Matrix4x4[] matrices,int[] ids,float[] weights){var result=new Matrix4x4();for(int i=0;i<ids.Length;i++)for(int j=0;j<16;j++)result[j]+=matrices[ids[i]][j]*weights[i];return result;}
  static bool Under(Transform t,string part){while(t!=null){if(t.name.StartsWith(part))return true;t=t.parent;}return false;}
  SkinnedMeshRenderer[] GeneratedRenderers(Part35 part,string key){var slot=part.kind=="hair"?cc.objHair[1]:cc.objClothes[0];return slot==null?new SkinnedMeshRenderer[0]:slot.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(r=>r.sharedMesh!=null&&r.sharedMesh.name.StartsWith("PMX2KK_"+part.kind+(Config.schema==2?"036__":"035__")+key)).ToArray();}
  static bool ClearRest(DynamicBoneCollider collider,Transform[] points,Dictionary<Transform,float> radii){foreach(var bone in points){float radius;if(!radii.TryGetValue(bone,out radius))radius=0;var before=bone.position;var after=before;collider.Collide(ref after,radius);if(Vector3.Distance(before,after)>1e-5f)return false;}return true;}
  List<DynamicBoneCollider> FitColliders(Transform chain,List<DynamicBoneCollider> original,Dictionary<Transform,float> radii){
   var points=chain.GetComponentsInChildren<Transform>().Where(t=>t!=chain).ToArray();var result=new List<DynamicBoneCollider>();
   foreach(var collider in original){if(ClearRest(collider,points,radii)){result.Add(collider);continue;}
    var go=new GameObject("PMX2KK fitted collider "+collider.name);roots.Add(go);go.transform.SetParent(collider.transform,false);var copy=go.AddComponent<DynamicBoneCollider>();copy.m_Center=collider.m_Center;copy.m_Direction=collider.m_Direction;copy.m_Bound=collider.m_Bound;float radius=collider.m_Radius,height=collider.m_Height;copy.m_Radius=0;copy.m_Height=0;
    if(!ClearRest(copy,points,radii)){copy.enabled=false;RejectedCollisionShapes++;continue;}
    float low=0,high=1;for(int i=0;i<20;i++){float scale=(low+high)*.5f;copy.m_Radius=radius*scale;copy.m_Height=height*scale;if(ClearRest(copy,points,radii))low=scale;else high=scale;}
    if(low<1e-4f){copy.enabled=false;RejectedCollisionShapes++;continue;}copy.m_Radius=radius*low*.999f;copy.m_Height=height*low*.999f;AdjustedCollisionShapes++;result.Add(copy);
   }return result;
  }
  void ApplyPhysics(string key){
   var nodes=new Dictionary<string,Transform>();var rest=new Dictionary<string,Matrix4x4>();var wrappers=new Dictionary<string,GameObject>();var anchorRest=neutral["cf_s_head"];
   var sourceNodes=new Dictionary<string,string>();var aliases=new Dictionary<string,string>();
   var parts=Config.physics.parts.Where(part=>GeneratedRenderers(part,key).Length>0).ToArray();var required=new HashSet<string>(parts.SelectMany(part=>part.vertices).SelectMany(v=>v.bones));bool grew;do{grew=false;foreach(var n in Config.physics.nodes)if(required.Contains(n.key)&&!String.IsNullOrEmpty(n.parent))grew|=required.Add(n.parent);}while(grew);
   foreach(var n in Config.physics.nodes.Where(n=>required.Contains(n.key))){
    var anchor=n.space=="head"?native["cf_s_head"]:native[n.anchor];var mat=n.space=="head"?anchorRest:neutral[n.anchor];Transform parent;
    // A PMX bone can occur in both exported hair and clothing. Share its
    // simulation only when identity, hierarchy and calibrated bind agree.
    var basis=mat*Matrix4x4.TRS(V(n.position),Quaternion.identity,Vector3.one);string source=n.key.Substring(n.key.IndexOf(':')+1),canonical;
    if(sourceNodes.TryGetValue(source,out canonical)){
     var original=Config.physics.nodes.First(x=>x.key==canonical);bool sameParent=String.IsNullOrEmpty(n.parent)&&String.IsNullOrEmpty(original.parent)||!String.IsNullOrEmpty(n.parent)&&!String.IsNullOrEmpty(original.parent)&&nodes.ContainsKey(n.parent)&&nodes[n.parent]==nodes[original.parent];float error=0;for(int j=0;j<16;j++)error=Mathf.Max(error,Mathf.Abs(basis[j]-rest[canonical][j]));
     var originalAnchor=original.space=="head"?anchorRest:neutral[original.anchor];error=Mathf.Max(error,Vector3.Distance(mat.MultiplyPoint3x4(V(n.@fixed)),originalAnchor.MultiplyPoint3x4(V(original.@fixed))));
     if(n.tail!=null&&original.tail!=null)error=Mathf.Max(error,Vector3.Distance(mat.MultiplyPoint3x4(V(n.tail)),originalAnchor.MultiplyPoint3x4(V(original.tail))));else if(n.tail!=original.tail)error=1;
     if(sameParent&&error<1e-5f){nodes[n.key]=nodes[canonical];rest[n.key]=rest[canonical];aliases[n.key]=canonical;continue;}
    }
    if(String.IsNullOrEmpty(n.parent)){var wrapper=new GameObject("PMX2KK fixed "+n.key);roots.Add(wrapper);wrapper.transform.SetParent(anchor,false);wrapper.transform.localPosition=V(n.@fixed);parent=wrapper.transform;wrappers.Add(n.key,wrapper);}
    else {if(!nodes.TryGetValue(n.parent,out parent))throw new Exception("Unordered physical chain "+n.key);}
    var go=new GameObject("PMX2KK dynamic "+n.key);go.transform.SetParent(parent,false);go.transform.position=anchor.TransformPoint(V(n.position));go.transform.rotation=anchor.rotation;nodes[n.key]=go.transform;rest[n.key]=basis;sourceNodes[source]=n.key;aliases[n.key]=n.key;
   }
   foreach(var part in parts){
    if(part.vertices.Length==0)continue;
    var renderers=GeneratedRenderers(part,key);
    if(renderers.Length==0)throw new Exception("No generated renderer for "+part.kind);
    foreach(var r in renderers){
     if(r.sharedMesh.vertexCount<3)continue;Remember(r);var mesh=Own(UnityEngine.Object.Instantiate(r.sharedMesh));var bones=r.bones.ToList();var binds=mesh.bindposes.ToList();var matrices=new List<Matrix4x4>();
     foreach(var b in bones){Matrix4x4 basis;if(!neutral.TryGetValue(b.name,out basis))basis=anchorRest*native["cf_s_head"].worldToLocalMatrix*b.localToWorldMatrix;matrices.Add(basis*binds[matrices.Count]);}
     var idsByName=new Dictionary<string,int>();foreach(var name in part.vertices.SelectMany(v=>v.bones).Distinct()){idsByName[name]=bones.Count;bones.Add(nodes[name]);binds.Add(rest[name].inverse);matrices.Add(Matrix4x4.identity);}
     var mm=matrices.ToArray();var positions=mesh.vertices;var normals=mesh.normals;var weights=mesh.boneWeights;var lookup=new Lookup35(part.vertices);int matched=0;
     for(int i=0;i<positions.Length;i++){
      var sample=lookup.Find(positions[i]);if(sample==null)continue;matched++;var old=weights[i];var oi=Indices(old);var ow=Weights(old);var before=Sum(mm,oi,ow);var destination=before.MultiplyPoint3x4(positions[i]);var row=new Dictionary<int,float>();float dynamicWeight=Mathf.Clamp01(sample.weights.Sum());
      for(int j=0;j<4;j++)if(ow[j]>0){float remaining=ow[j]*(1-dynamicWeight);if(Config.schema==2&&sample.replaced_bones!=null){float replaced=0;for(int k=0;k<sample.replaced_bones.Length;k++)if(sample.replaced_bones[k]==bones[oi[j]].name)replaced+=sample.replaced_weights[k];remaining=Mathf.Max(0,ow[j]-replaced);}row[oi[j]]=row.ContainsKey(oi[j])?row[oi[j]]+remaining:remaining;}
      for(int j=0;j<sample.bones.Length;j++){int id=idsByName[sample.bones[j]];row[id]=sample.weights[j];}
      var top=row.Where(x=>x.Value>1e-8f).OrderByDescending(x=>x.Value).Take(4).ToArray();var ni=top.Select(x=>x.Key).ToArray();float total=top.Sum(x=>x.Value);var nw=top.Select(x=>x.Value/total).ToArray();var after=Sum(mm,ni,nw);if(Mathf.Abs(after.determinant)<1e-9f)throw new Exception("Singular dynamic bind");positions[i]=after.inverse.MultiplyPoint3x4(destination);MaximumNeutralRebindError=Mathf.Max(MaximumNeutralRebindError,Vector3.Distance(after.MultiplyPoint3x4(positions[i]),destination));
      normals[i]=after.transpose.MultiplyVector(before.inverse.transpose.MultiplyVector(normals[i])).normalized;weights[i]=BW(ni,nw);
     }
     if(matched<part.vertices.Length*.8f)throw new Exception("Physical vertex lookup failed for "+part.kind+" "+r.name);PhysicsVertices+=matched;mesh.vertices=positions;mesh.normals=normals;mesh.boneWeights=weights;mesh.bindposes=binds.ToArray();mesh.RecalculateBounds();AssignSkin(r,mesh,bones.ToArray());restore.First(x=>x.renderer==r).patchedMesh=mesh;
    }
   }
   foreach(var n in Config.physics.nodes.Where(n=>required.Contains(n.key)&&n.tail!=null)){var bone=nodes[n.key];if(bone.childCount!=0)continue;var terminal=new GameObject("PMX2KK terminal "+n.key);terminal.transform.SetParent(bone,false);var anchor=n.space=="head"?native["cf_s_head"]:native[n.anchor];terminal.transform.position=anchor.TransformPoint(V(n.tail));}
   var template=cc.objHair.Where(o=>o!=null).SelectMany(o=>o.GetComponentsInChildren<DynamicBone>(true)).FirstOrDefault();var colliders=cc.objBodyBone.GetComponentsInChildren<DynamicBoneCollider>(true).Where(c=>c.enabled&&c.gameObject.activeInHierarchy&&c.m_Bound==DynamicBoneCollider.Bound.Outside&&c.m_Radius>0).ToList();CollisionShapes=colliders.Count;
   var radii=Config.physics.nodes.Where(n=>required.Contains(n.key)).GroupBy(n=>nodes[n.key]).ToDictionary(g=>g.Key,g=>g.Max(n=>n.radius));foreach(var pair in nodes)foreach(Transform child in pair.Value)if(child.name.StartsWith("PMX2KK terminal "))radii[child]=0;
   foreach(var pair in wrappers){var settings=pair.Value.AddComponent<PhysicsRadii35>();settings.WorldRadii=radii;settings.BendLimits=Config.physics.nodes.Where(v=>required.Contains(v.key)&&v.bend_limit>=0).GroupBy(v=>nodes[v.key]).ToDictionary(g=>g.Key,g=>g.Min(v=>v.bend_limit));var n=Config.physics.nodes.First(x=>x.key==pair.Key);var db=pair.Value.AddComponent<DynamicBone>();db.m_Exclusions=new List<Transform>();db.m_notRolls=new List<Transform>();db.enabled=false;db.m_Root=nodes[pair.Key];db.m_UpdateRate=template==null?60:template.m_UpdateRate;db.m_Damping=template==null ? .35f:template.m_Damping;db.m_Elasticity=template==null ? .15f:template.m_Elasticity;db.m_Stiffness=template==null ? .2f:template.m_Stiffness;db.m_Inert=template==null ? .5f:template.m_Inert;if(template!=null){db.m_DampingDistrib=template.m_DampingDistrib;db.m_ElasticityDistrib=template.m_ElasticityDistrib;db.m_StiffnessDistrib=template.m_StiffnessDistrib;db.m_InertDistrib=template.m_InertDistrib;}db.m_Radius=n.radius;db.m_Colliders=FitColliders(nodes[pair.Key],colliders,radii);db.m_EndLength=0;db.m_Gravity=template==null?Vector3.zero:template.m_Gravity;db.m_DistantDisable=false;db.enabled=true;typeof(DynamicBone).GetMethod("SetupParticles",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).Invoke(db,null);DynamicChains++;}
   cloth=new ClothCoupling41(wrappers.Values.Select(w=>w.GetComponent<DynamicBone>()));ClothLinks=0;SourcePhysicsGroups=cloth.GroupCount;SharedSourceBones=aliases.Count(p=>p.Key!=p.Value);
  }
  public void SuspendForReload(){Cleanup();next=0;}
  void Cleanup(){
   var contacts=Contacts;Contacts=null;if(contacts!=null)contacts.Dispose();ContactMeshes=0;
   cloth=null;ClothLinks=SourcePhysicsGroups=SharedSourceBones=0;secondaryFrame=-1;
   if(nativeMotion!=null){nativeMotion.Dispose();nativeMotion=null;}NativePhysicsBones=NativeGazeBones=0;StopAllCoroutines();foreach(var root in roots)if(root!=null)Destroy(root);roots.Clear();
   foreach(var item in restore)if(item.renderer!=null){
    if(item.patchedMesh!=null&&item.renderer.sharedMesh==item.patchedMesh&&item.mesh!=null){bool visible=item.renderer.enabled;item.renderer.enabled=false;item.renderer.sharedMesh=null;item.renderer.bones=item.bones;item.renderer.rootBone=item.rootBone;item.renderer.sharedMesh=item.mesh;item.renderer.enabled=visible;}
    var current=item.renderer.sharedMaterials;bool changed=false;for(int i=0;i<current.Length&&i<item.materials.Length;i++)if(current[i]!=null&&allocated.Contains(current[i])){var original=item.materials[i];if(original==null&&item.renderer==Body&&cc!=null)original=cc.customMatBody;if(original!=null){current[i]=original;changed=true;}}if(item.renderer==Body&&current.Length>item.materials.Length){current=current.Take(item.materials.Length).ToArray();changed=true;}if(changed)item.renderer.sharedMaterials=current;
   }restore.Clear();foreach(var obj in allocated)if(obj!=null)Destroy(obj);allocated.Clear();collarMorph=null;CollarMorphs=0;ColoredBodyMaterial=null;ColoredBodyTexture=null;ColoredCollarMaterial=null;ColoredCollarTexture=null;watchedFace=null;watchedBody=null;watchedClothes=null;watchedHair=null;Ready=false;Failed=false;busy=false;DynamicChains=CollisionShapes=AdjustedCollisionShapes=RejectedCollisionShapes=PhysicsVertices=BodyAddedVertices=0;MaximumNeutralRebindError=0;Status="waiting";
  }
  void OnDestroy(){Cleanup();}
 }
 public sealed class Lookup35 {
  readonly Dictionary<string,List<Sample35>> bins=new Dictionary<string,List<Sample35>>();const float Unit=10000;
  static string Key(int x,int y,int z){return x+"/"+y+"/"+z;}
  public Lookup35(IEnumerable<Sample35> samples){foreach(var s in samples){var p=Integration35.V(s.position);string key=Key(Mathf.RoundToInt(p.x*Unit),Mathf.RoundToInt(p.y*Unit),Mathf.RoundToInt(p.z*Unit));List<Sample35> list;if(!bins.TryGetValue(key,out list))bins[key]=list=new List<Sample35>();list.Add(s);}}
  public Sample35 Find(Vector3 p){int x=Mathf.RoundToInt(p.x*Unit),y=Mathf.RoundToInt(p.y*Unit),z=Mathf.RoundToInt(p.z*Unit);Sample35 best=null;float distance=6.25e-8f;for(int a=-1;a<=1;a++)for(int b=-1;b<=1;b++)for(int c=-1;c<=1;c++){List<Sample35> list;if(!bins.TryGetValue(Key(x+a,y+b,z+c),out list))continue;foreach(var s in list){float d=(Integration35.V(s.position)-p).sqrMagnitude;if(d<distance){distance=d;best=s;}}}return best;}
 }
}





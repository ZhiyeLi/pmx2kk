using System;
using System.Linq;
using System.Collections.Generic;
using UnityEngine;
namespace PMX2KK {
 [Serializable] public class SkinColorProof38 {public bool enabled,applied;public Color source,target,aligned;public Vector3 linearGain,requestedGain;public float exposureScale,bodySampleThreshold;public int transformedPixels,clippedPixels,sourceSamples,bodySamples;public string method;}
 public static class SeamColor35 {
  class Patch {public SkinnedMeshRenderer renderer;public int slot;public Material material;public Texture2D texture;public float[] mask;public Color tint;public float[] skinMask;}
  static Texture2D Read(Integration35 owner,Texture input){
   if(input==null)throw new Exception("Skin color texture missing");var temp=RenderTexture.GetTemporary(input.width,input.height,0,RenderTextureFormat.ARGB32,RenderTextureReadWrite.Default);var prior=RenderTexture.active;try{Graphics.Blit(input,temp);RenderTexture.active=temp;var image=owner.Own(new Texture2D(input.width,input.height,TextureFormat.RGBA32,false));image.ReadPixels(new Rect(0,0,input.width,input.height),0,0);image.Apply();return image;}finally{RenderTexture.active=prior;RenderTexture.ReleaseTemporary(temp);}
  }
  static float Cross(Vector2 a,Vector2 b){return a.x*b.y-a.y*b.x;}
  static float[] Raster(Mesh mesh,int[] triangles,float[] weights,int width,int height){
   var uv=mesh.uv;var mask=new float[width*height];
   for(int i=0;i<triangles.Length;i+=3){int a=triangles[i],b=triangles[i+1],c=triangles[i+2];if(Mathf.Max(weights[a],Mathf.Max(weights[b],weights[c]))<1e-6f)continue;var p=uv[a];var e=uv[b]-p;var f=uv[c]-p;float det=Cross(e,f);if(Mathf.Abs(det)<1e-12f)continue;
    int x0=Mathf.Clamp(Mathf.FloorToInt(Mathf.Min(p.x,Mathf.Min(uv[b].x,uv[c].x))*width),0,width-1),x1=Mathf.Clamp(Mathf.CeilToInt(Mathf.Max(p.x,Mathf.Max(uv[b].x,uv[c].x))*width),0,width-1);int y0=Mathf.Clamp(Mathf.FloorToInt(Mathf.Min(p.y,Mathf.Min(uv[b].y,uv[c].y))*height),0,height-1),y1=Mathf.Clamp(Mathf.CeilToInt(Mathf.Max(p.y,Mathf.Max(uv[b].y,uv[c].y))*height),0,height-1);
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){var q=new Vector2((x+.5f)/width,(y+.5f)/height)-p;float u=Cross(q,f)/det,v=Cross(e,q)/det;if(u<-.002f||v<-.002f||u+v>1.002f)continue;int index=y*width+x;mask[index]=Mathf.Max(mask[index],Mathf.Clamp01(weights[a]*(1-u-v)+weights[b]*u+weights[c]*v));}
   }
   // Pad only UV island borders, avoiding bilinear-filter color gaps.
   for(int pass=0;pass<2;pass++){var old=(float[])mask.Clone();for(int y=1;y<height-1;y++)for(int x=1;x<width-1;x++){int i=y*width+x;if(old[i]>0)continue;mask[i]=Mathf.Max(Mathf.Max(old[i-1],old[i+1]),Mathf.Max(old[i-width],old[i+width]));}}
   return mask;
  }
  static Color Tint(Material material){return material.HasProperty("_Color")?material.GetColor("_Color"):Color.white;}
  static Color Median(List<Color> colors,string region="aligned face"){if(colors.Count<3)throw new Exception("Insufficient visible skin color samples: "+region+", count="+colors.Count);return new Color(colors.Select(c=>c.r).OrderBy(x=>x).ElementAt(colors.Count/2),colors.Select(c=>c.g).OrderBy(x=>x).ElementAt(colors.Count/2),colors.Select(c=>c.b).OrderBy(x=>x).ElementAt(colors.Count/2),1);}
  static List<Color> Samples(Patch patch,float threshold=.7f){var pixels=patch.texture.GetPixels();var result=new List<Color>();for(int i=0;i<pixels.Length;i++)if(patch.mask[i]>threshold&&pixels[i].a>.9f){Color c=pixels[i]*patch.tint;float h,s,v;Color.RGBToHSV(c,out h,out s,out v);if(v>.12f&&(s>.02f||v<.96f))result.Add(c);}return result;}
  static float Warm(Color c){float h,s,v;Color.RGBToHSV(c,out h,out s,out v);return s<.02f?-1:Mathf.Cos((h-.075f)*Mathf.PI*2);}
  static Color LinearAlign(Color pixel,Color tint,Vector3 gain,out bool clipped){
   var effective=(pixel*tint).linear;var linear=new Color(effective.r*gain.x,effective.g*gain.y,effective.b*gain.z,1);clipped=linear.r>1.00001f||linear.g>1.00001f||linear.b>1.00001f;var color=linear.gamma;
   return new Color(Mathf.Clamp01(color.r/Mathf.Max(tint.r,.001f)),Mathf.Clamp01(color.g/Mathf.Max(tint.g,.001f)),Mathf.Clamp01(color.b/Mathf.Max(tint.b,.001f)),pixel.a);
  }
  static float[] CheekSamples(SkinnedMeshRenderer face,float[] seam){
   var mesh=face.sharedMesh;int left=Array.FindIndex(face.bones,bone=>bone!=null&&bone.name=="EyeTargetL"),right=Array.FindIndex(face.bones,bone=>bone!=null&&bone.name=="EyeTargetR");
   if(left<0||right<0)throw new Exception("Global face skin alignment requires measured eye anchors");
   var a=mesh.bindposes[left].inverse.MultiplyPoint3x4(Vector3.zero);var b=mesh.bindposes[right].inverse.MultiplyPoint3x4(Vector3.zero);var center=(a+b)*.5f;float span=Vector3.Distance(a,b);
   if(span<1e-6f)throw new Exception("Degenerate eye anchors for face skin sampling");
   var points=mesh.vertices;var normals=mesh.normals;var result=new float[points.Length];
   // Bilateral cheek band measured relative to this head's own eyes. Forehead
   // shadow occupies large UV space and often sits behind bangs; exclude it.
   for(int i=0;i<points.Length;i++){var q=(points[i]-center)/span;result[i]=normals[i].z>.35f&&seam[i]<.05f&&q.y<-.12f&&q.y>-.65f&&Mathf.Abs(q.x)>.15f&&Mathf.Abs(q.x)<.65f?1f:0f;}
   return result;
  }
  public static string Apply(Integration35 owner,ChaControl cc){
   var patches=new List<Patch>();var body=owner.Body;var config=owner.Config.body;var source=cc.customMatBody;var bodyImage=Read(owner,source.mainTexture);var bodyWeights=config.body_mask.Concat(Enumerable.Repeat(1f,config.added.Length)).ToArray();var bodyPatch=new Patch{renderer=body,slot=0,material=body.sharedMaterials[0],texture=bodyImage,mask=Raster(body.sharedMesh,body.sharedMesh.GetTriangles(0),bodyWeights,bodyImage.width,bodyImage.height),tint=Tint(source)};patches.Add(bodyPatch);
   var face=owner.Face;var lookup=new Lookup35(owner.Config.headSamples);var vertices=face.sharedMesh.vertices;var weights=vertices.Select(v=>{var sample=lookup.Find(v);return sample==null?0:sample.weight;}).ToArray();var sourceColors=new List<Color>();var sampling=new List<Patch>();var setting=owner.Config.skinColor;bool align=setting!=null&&setting.enabled;var skinSlots=new HashSet<int>(setting!=null&&setting.slots!=null?setting.slots:new int[0]);var sampleWeights=align?CheekSamples(face,weights):face.sharedMesh.normals.Select((n,i)=>n.z>.35f&&weights[i]<.05f?1f:0f).ToArray();
   for(int slot=1;slot<face.sharedMesh.subMeshCount;slot++){
    // The face skin and neck may occupy separate materials. A sampling-only
    // face slot must not be discarded just because it has no seam vertices.
    var triangles=face.sharedMesh.GetTriangles(slot);bool whole=align&&skinSlots.Contains(slot),sample=align?skinSlots.Contains(slot):slot==1;bool seam=triangles.Any(i=>weights[i]>0);if(!seam&&!whole&&!sample)continue;var material=face.sharedMaterials[slot];var image=Read(owner,material.mainTexture);var patch=new Patch{renderer=face,slot=slot,material=material,texture=image,mask=Raster(face.sharedMesh,triangles,weights,image.width,image.height),tint=Tint(material)};
    if(whole)patch.skinMask=Raster(face.sharedMesh,triangles,Enumerable.Repeat(1f,vertices.Length).ToArray(),image.width,image.height);
    if(seam||whole)patches.Add(patch);
    if(sample){var skinPatch=new Patch{texture=image,tint=patch.tint,mask=Raster(face.sharedMesh,triangles,sampleWeights,image.width,image.height)};sampling.Add(skinPatch);sourceColors.AddRange(Samples(skinPatch));}
   }
   // Reconstruction can remove every native triangle above the fixed 0.7
   // mask level. Sample the strongest surviving neck band in that case only;
   // keep the seam mask, alpha/chroma tests and all geometry unchanged.
   float bodyThreshold=.7f;var bodyColors=Samples(bodyPatch);float maskPeak=bodyPatch.mask.Max();
   if(bodyColors.Count<3&&maskPeak>1e-6f&&maskPeak<=bodyThreshold){bodyThreshold=maskPeak*.7f;bodyColors=Samples(bodyPatch,bodyThreshold);}
   var headMedian=Median(sourceColors,"source face; eligible vertices="+sampleWeights.Count(w=>w>.7f)+"; sampling slots="+sampling.Count);var bodyMedian=Median(bodyColors,"KK body neck; mask peak="+maskPeak+"; threshold="+bodyThreshold);var proof=new SkinColorProof38{enabled=align,source=headMedian,target=bodyMedian,aligned=headMedian,linearGain=Vector3.one,requestedGain=Vector3.one,exposureScale=1,bodySampleThreshold=bodyThreshold,sourceSamples=sourceColors.Count,bodySamples=bodyColors.Count,method="face skin sampling independent of seam slots; body neck mask with surviving-band fallback; linear-light RGB diagonal alignment to body skin; shared exposure headroom prevents clipped texture highlights; FACE UV islands only; alpha preserved; before local seam gradient"};owner.SkinColorProof=proof;
   if(align){
    var h=headMedian.linear;var b=bodyMedian.linear;var gain=new Vector3(b.r/Mathf.Max(h.r,.0001f),b.g/Mathf.Max(h.g,.0001f),b.b/Mathf.Max(h.b,.0001f));proof.requestedGain=gain;
    // One common exposure factor retains the requested chromatic ratios while
    // leaving space for existing painted highlights. Never flatten them by clipping.
    float peak=1;
    foreach(var patch in patches.Where(x=>x.skinMask!=null)){var pixels=patch.texture.GetPixels();for(int i=0;i<pixels.Length;i++){if(patch.skinMask[i]<=0||pixels[i].a<=0)continue;var c=(pixels[i]*patch.tint).linear;var ceiling=patch.tint.linear;peak=Mathf.Max(peak,Mathf.Max(c.r*gain.x/Mathf.Max(ceiling.r,.0001f),Mathf.Max(c.g*gain.y/Mathf.Max(ceiling.g,.0001f),c.b*gain.z/Mathf.Max(ceiling.b,.0001f))));}}
    proof.exposureScale=1/peak;gain*=proof.exposureScale;proof.linearGain=gain;
    foreach(var patch in patches.Where(x=>x.skinMask!=null)){
     var pixels=patch.texture.GetPixels();for(int i=0;i<pixels.Length;i++){if(patch.skinMask[i]<=0||pixels[i].a<=0)continue;bool clipped;var color=LinearAlign(pixels[i],patch.tint,gain,out clipped);float alpha=pixels[i].a;pixels[i]=Color.Lerp(pixels[i],color,patch.skinMask[i]);pixels[i].a=alpha;proof.transformedPixels++;if(clipped)proof.clippedPixels++;}patch.texture.SetPixels(pixels);patch.texture.Apply();
    }
    sourceColors=sourceColors.Select(c=>{bool clipped;return LinearAlign(c,Color.white,gain,out clipped);}).ToList();headMedian=Median(sourceColors);proof.aligned=headMedian;proof.applied=proof.transformedPixels>0;
   }
   var target=Warm(headMedian)>Warm(bodyMedian)?headMedian:bodyMedian;float targetH,targetS,targetV;Color.RGBToHSV(target,out targetH,out targetS,out targetV);
   foreach(var patch in patches){var pixels=patch.texture.GetPixels();for(int i=0;i<pixels.Length;i++){float weight=patch.mask[i];if(weight<=0)continue;weight=weight*weight*(3-2*weight);var old=pixels[i];var effective=old*patch.tint;float h,s,v;Color.RGBToHSV(effective,out h,out s,out v);float hue=(h+Mathf.DeltaAngle(h*360,targetH*360)/360*weight+1)%1;var color=Color.HSVToRGB(hue,Mathf.Lerp(s,targetS,weight),Mathf.Lerp(v,targetV,weight));pixels[i]=new Color(Mathf.Clamp01(color.r/Mathf.Max(patch.tint.r,.001f)),Mathf.Clamp01(color.g/Mathf.Max(patch.tint.g,.001f)),Mathf.Clamp01(color.b/Mathf.Max(patch.tint.b,.001f)),old.a);}patch.texture.SetPixels(pixels);patch.texture.Apply();var material=owner.Own(new Material(patch.material));material.name="PMX2KK seam "+patch.material.name;material.mainTexture=patch.texture;var materials=patch.renderer.sharedMaterials;materials[patch.slot]=material;patch.renderer.sharedMaterials=materials;if(patch.renderer==body){owner.ColoredBodyMaterial=material;owner.ColoredBodyTexture=patch.texture;}}
   var solid=owner.Own(new Texture2D(1,1,TextureFormat.RGBA32,false));solid.SetPixel(0,0,target);solid.Apply();var collar=owner.Own(new Material(source));collar.name="PMX2KK collar skin";collar.mainTexture=solid;var bodyMaterials=body.sharedMaterials;bodyMaterials[bodyMaterials.Length-1]=collar;body.sharedMaterials=bodyMaterials;owner.ColoredCollarMaterial=collar;owner.ColoredCollarTexture=solid;
   return "head="+headMedian+" body="+bodyMedian+" warmTarget="+target+" headSamples="+sourceColors.Count+" bodySamples="+bodyColors.Count+" bodySampleThreshold="+bodyThreshold+" patches="+patches.Count+" globalSkin="+proof.applied+" linearGain="+proof.linearGain+" clipped="+proof.clippedPixels+"/"+proof.transformedPixels;
  }
 }
}

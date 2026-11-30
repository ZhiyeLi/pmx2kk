using UnityEngine;
namespace PMX2KK {
 // Snapshot KK's convention: z scale, and (height-radius)/2 endpoints.
 // This deliberately differs from Unity's built-in CapsuleCollider.
 public struct CollisionShape42 {
  public Vector3 A,B,Min,Max,Axis;public float Radius,InverseLengthSquared;public bool Enabled,Inside;
  public void Read(DynamicBoneCollider source){
   Enabled=source!=null&&source.enabled&&source.gameObject.activeInHierarchy;if(!Enabled)return;
   var t=source.transform;Radius=source.m_Radius*Mathf.Abs(t.lossyScale.z);
   float extent=Mathf.Max(0,(source.m_Height-source.m_Radius)*.5f);var offset=Vector3.zero;offset[(int)source.m_Direction]=extent;
   var matrix=t.localToWorldMatrix;A=matrix.MultiplyPoint3x4(source.m_Center-offset);B=matrix.MultiplyPoint3x4(source.m_Center+offset);
   Axis=B-A;float squared=Axis.sqrMagnitude;InverseLengthSquared=squared>1e-18f?1/squared:0;
   Min=Vector3.Min(A,B)-Vector3.one*Radius;Max=Vector3.Max(A,B)+Vector3.one*Radius;Inside=source.m_Bound==DynamicBoneCollider.Bound.Inside;
  }
  public bool Intersects(Vector3 min,Vector3 max){return Enabled&&(Inside||(Min.x<=max.x&&Max.x>=min.x&&Min.y<=max.y&&Max.y>=min.y&&Min.z<=max.z&&Max.z>=min.z));}
  public Vector3 Closest(Vector3 point){return A+Axis*Mathf.Clamp01(Vector3.Dot(point-A,Axis)*InverseLengthSquared);}
  public float Penetration(Vector3 point,float particleRadius){float radius=Radius+particleRadius,squared=(point-Closest(point)).sqrMagnitude;if(Inside)return squared>radius*radius?Mathf.Sqrt(squared)-radius:0;return squared>0&&squared<radius*radius?radius-Mathf.Sqrt(squared):0;}
  public float Project(ref Vector3 point,float particleRadius){var center=Closest(point);var delta=point-center;float squared=delta.sqrMagnitude,radius=Radius+particleRadius;if(Inside?squared<=radius*radius:squared<=0||squared>=radius*radius)return 0;float distance=Mathf.Sqrt(squared);point=center+delta*(radius/distance);return Mathf.Abs(radius-distance);}
 }
}

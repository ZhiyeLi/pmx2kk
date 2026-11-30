using System;
using System.IO;
using System.Linq;
using System.Globalization;
using UnityPlugin;
using SlimDX;

// The FBX importer transforms neutral geometry but not morph deltas, and its
// CreateMorph submesh lookup is ambiguous for equal-sized material sections.
// Use the exporter's indexed Unity-local deltas, checking geometry before write.
public static class PMX2KKSourceMorphWriter {
    static float ReadFinite(BinaryReader reader) {
        float x = reader.ReadSingle();
        if (Single.IsNaN(x) || Single.IsInfinity(x)) throw new InvalidDataException("Non-finite expression data");
        return x;
    }
    static Vector3 ReadVector(BinaryReader reader) {
        return new Vector3(ReadFinite(reader), ReadFinite(reader), ReadFinite(reader));
    }
    public static string Write(SkinnedMeshRenderer renderer, MeshBlendShapeChannel[] channels, string path) {
        var mesh = renderer.m_Mesh.instance;
        var imported = new Operations.vMesh(renderer, true, false);
        using (var reader = new BinaryReader(File.OpenRead(path))) {
            if (reader.ReadInt32() != 0x4b4b5348 || reader.ReadInt32() != 1)
                throw new InvalidDataException("Rebuild source head: invalid expression payload");
            int vertices = reader.ReadInt32(), parts = reader.ReadInt32(), count = reader.ReadInt32();
            if (vertices != mesh.m_VertexData.m_VertexCount || parts != imported.submeshes.Count || count != channels.Length)
                throw new InvalidDataException("Source expression vertex/material/channel count mismatch; rebuild required");
            foreach (var part in imported.submeshes)
                if (reader.ReadInt32() != part.vertexList.Count) throw new InvalidDataException("Source expression submesh order mismatch");
            float maxPositionError = 0, maxUvError = 0;
            foreach (var part in imported.submeshes) foreach (var vertex in part.vertexList) {
                float error = Vector3.Distance(ReadVector(reader), vertex.position);
                float uvError = Math.Max(Math.Abs(ReadFinite(reader) - vertex.uv[0]), Math.Abs(ReadFinite(reader) - vertex.uv[1]));
                maxPositionError = Math.Max(maxPositionError, error); maxUvError = Math.Max(maxUvError, uvError);
                if (error > 0.00001f || uvError > 0.00001f)
                    throw new InvalidDataException("Source expression vertex order/basis mismatch; refusing corrupt morphs");
            }
            var shapes = mesh.m_Shapes;
            shapes.vertices.Clear(); shapes.shapes.Clear(); shapes.channels.Clear(); shapes.fullWeights.Clear();
            renderer.m_BlendShapeWeights.Clear();
            for (int channel = 0; channel < count; channel++) {
                int size = reader.ReadInt32();
                if (size < 0 || size > vertices) throw new InvalidDataException("Invalid sparse expression size");
                var shape = new MeshBlendShape { firstVertex = (uint)shapes.vertices.Count, vertexCount = (uint)size, hasNormals = false, hasTangents = false };
                uint previous = 0;
                for (int i = 0; i < size; i++) {
                    uint index = reader.ReadUInt32();
                    if (index >= vertices || (i > 0 && index <= previous)) throw new InvalidDataException("Invalid expression vertex index");
                    previous = index;
                    shapes.vertices.Add(new BlendShapeVertex { index = index, vertex = ReadVector(reader), normal = Vector3.Zero, tangent = Vector3.Zero });
                }
                shapes.shapes.Add(shape);
                shapes.channels.Add(new MeshBlendShapeChannel { name = channels[channel].name, nameHash = channels[channel].nameHash, frameIndex = channel, frameCount = 1 });
                shapes.fullWeights.Add(100f); renderer.m_BlendShapeWeights.Add(0f);
            }
            if (reader.BaseStream.Position != reader.BaseStream.Length) throw new InvalidDataException("Unexpected expression data tail");
            return "{\"channels\":" + count + ",\"vertices\":" + vertices + ",\"sparse_deltas\":" + shapes.vertices.Count
                + ",\"max_position_error\":" + maxPositionError.ToString("R", CultureInfo.InvariantCulture)
                + ",\"max_uv_error\":" + maxUvError.ToString("R", CultureInfo.InvariantCulture)
                + ",\"space\":\"Unity mesh-local\",\"indexed_shapes\":true}";
        }
    }
}
